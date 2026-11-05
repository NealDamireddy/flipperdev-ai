import hashlib
from pathlib import Path

import pytest

from flipper_hardware import HarnessError, rpc
from flipper_hardware.device import Device, MAX_FIXTURE_BYTES, MAX_FIXTURE_ENTRIES
from test_rpc import Wire, decode_write


NORMAL = "/ext/apps_data/hw_verify_coach_normal"
FAILURE = "/ext/apps_data/hw_verify_coach_failure"


def fixture_device(tmp_path, *frames):
    wire = Wire(b"".join(frames))
    device = Device(None, tmp_path)
    device._mode = "rpc"
    device._rpc = rpc.Rpc(wire, 0.1)
    device._rpc_version = (0, 25)
    device._identity = {
        "firmware.origin.fork": "Official", "firmware.version": "1.5.1",
        "firmware.commit.hash": "9e810dc3", "firmware.commit.dirty": "false",
        "firmware.api.major": "88", "firmware.api.minor": "2",
        "protobuf.version.major": "0", "protobuf.version.minor": "25",
    }
    return device, wire


def stat(command, size=0, *, directory=False):
    return rpc.encode(command, rpc.STORAGE_STAT_RESPONSE, rpc.blob(1, rpc.uint(1, directory) + rpc.uint(3, size)))


def missing(command):
    return rpc.encode(command, rpc.EMPTY, status=7)


def read(command, content, *, more=False):
    return rpc.encode(command, rpc.STORAGE_READ_RESPONSE, rpc.blob(1, rpc.blob(4, content)), has_next=more)


def entry(name, *, directory=False, size=0):
    return rpc.blob(1, rpc.blob(2, name.encode()) + rpc.uint(1, directory) + rpc.uint(3, size))


def test_fixture_list_handles_repeated_entries_and_pages(tmp_path):
    device, wire = fixture_device(
        tmp_path,
        rpc.encode(1, 8, entry("a.txt", size=7) + entry("subdir", directory=True), has_next=True),
        rpc.encode(1, 8, entry("b.txt", size=20)),
    )
    assert device.list_fixture(NORMAL)["entries"] == [
        {"name": "a.txt", "type": "file", "size": 7},
        {"name": "subdir", "type": "directory", "size": 0},
        {"name": "b.txt", "type": "file", "size": 20},
    ]
    assert rpc.fields(decode_write(wire.writes[0])[7]) == {1: NORMAL.encode()}


def test_list_limit_does_not_leave_continuation_for_next_request(tmp_path):
    page = entry("some.txt") * (MAX_FIXTURE_ENTRIES + 1)
    device, _ = fixture_device(
        tmp_path, rpc.encode(1, 8, page, has_next=True), rpc.encode(1, 8, entry("final.txt")),
        rpc.encode(2, 8),
    )
    with pytest.raises(HarnessError, match="entry limit"):
        device.list_fixture(NORMAL)
    assert device.list_fixture(NORMAL)["entries"] == []


@pytest.mark.parametrize("path", [
    NORMAL + "/../coach_watch", NORMAL + "//file", NORMAL + "/file/", NORMAL + "/file.",
    NORMAL + "/.\x00", NORMAL + "\\file", NORMAL + "/x/.. ", NORMAL + "_extra", NORMAL.upper(),
    "/ext/apps_data/coach_watch", "/ext/apps_data", "/int/apps_data/hw_verify_coach_normal",
])
def test_fixture_paths_are_allowlisted_before_rpc(tmp_path, path):
    device, wire = fixture_device(tmp_path)
    for action in (device.list_fixture, device.read_fixture,
                   lambda value: device.write_new_fixture(value, b"x"),
                   lambda value: device.remove_fixture_file(value, "0" * 64)):
        with pytest.raises(HarnessError) as error:
            action(path)
        assert error.value.code == "invalid_remote_path"
    assert wire.writes == []


def test_fixture_mutations_require_pinned_firmware(tmp_path):
    device, wire = fixture_device(tmp_path)
    device._identity["firmware.commit.dirty"] = "true"
    for action in (lambda: device.write_new_fixture(FAILURE, b"x"),
                   lambda: device.remove_fixture_file(FAILURE, "0" * 64)):
        with pytest.raises(HarnessError) as error:
            action()
        assert error.value.code == "firmware_mismatch"
    assert wire.writes == []


def test_fixture_read_uses_bounded_binary_evidence(tmp_path):
    content = bytes(512) + b"\xff"
    device, _ = fixture_device(tmp_path, stat(1, len(content)), read(2, content[:512], more=True),
                               read(2, content[512:]))
    receipt = device.read_fixture(NORMAL + "/test_01.txt")
    assert receipt["bytes"] == len(content)
    assert receipt["sha256"] == hashlib.sha256(content).hexdigest()
    assert Path(receipt["raw"]["path"]).read_bytes() == content


def test_fixture_read_rejects_large_file_without_streaming(tmp_path):
    device, wire = fixture_device(tmp_path, stat(1, MAX_FIXTURE_BYTES + 1))
    with pytest.raises(HarnessError) as error:
        device.read_fixture(NORMAL + "/large.txt")
    assert error.value.code == "rpc_storage_size"
    assert len(wire.writes) == 1


def test_write_new_and_remove_matching_regular_file_at_root(tmp_path):
    sentinel = b"coach-failure-sentinel"
    device, wire = fixture_device(
        tmp_path, missing(1), rpc.encode(2, rpc.EMPTY), stat(3, len(sentinel)), read(4, sentinel),
        stat(5, len(sentinel)), read(6, sentinel), rpc.encode(7, rpc.EMPTY), missing(8),
    )
    created = device.write_new_fixture(FAILURE, sentinel)
    assert created["verified"]
    assert created["sha256"] == hashlib.sha256(sentinel).hexdigest()
    deleted = device.remove_fixture_file(FAILURE, created["sha256"].upper())
    assert deleted["removed"] and deleted["verified"]
    messages = list(map(decode_write, wire.writes))
    assert [list(message)[-1] for message in messages] == [24, 11, 24, 9, 24, 9, 12, 24]
    assert rpc.fields(messages[6][12]) == {1: FAILURE.encode(), 2: 0}


@pytest.mark.parametrize("directory", [False, True])
def test_write_new_refuses_existing_file_or_directory(tmp_path, directory):
    device, wire = fixture_device(tmp_path, stat(1, directory=directory))
    with pytest.raises(HarnessError) as error:
        device.write_new_fixture(FAILURE, b"x")
    assert error.value.code == "fixture_exists"
    assert len(wire.writes) == 1


def test_remove_refuses_wrong_digest_and_directory(tmp_path):
    device, wire = fixture_device(tmp_path, stat(1, 1), read(2, b"x"), stat(3, directory=True))
    with pytest.raises(HarnessError) as error:
        device.remove_fixture_file(FAILURE, "0" * 64)
    assert error.value.code == "fixture_hash_mismatch"
    with pytest.raises(HarnessError) as error:
        device.remove_fixture_file(FAILURE, "0" * 64)
    assert error.value.code == "fixture_not_file"
    assert [list(decode_write(frame))[-1] for frame in wire.writes] == [24, 9, 24]
