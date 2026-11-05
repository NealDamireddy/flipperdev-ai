import hashlib

import pytest

from flipper_hardware import HarnessError, rpc
from flipper_hardware.device import Device
from test_fixture_storage import NORMAL, entry, fixture_device, missing, read, stat
from test_rpc import Wire, decode_write
from test_uninstall import idle


ROOT = "/ext/apps_data/hw_verify_public_app"
OTHER = "/ext/apps_data/hw_verify_other_2"
EMPTY_LIST = rpc.encode(2, rpc.STORAGE_LIST_RESPONSE)


def configured_device(tmp_path, *frames, roots=(ROOT,)):
    device = Device(None, tmp_path, fixture_roots=roots)
    wire = Wire(b"".join(frames))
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


def assert_fixture_rejected(device, path):
    for operation in (device.list_fixture, device.read_fixture,
                      lambda p: device.write_new_fixture(p, b"x"),
                      lambda p: device.remove_fixture_file(p, "0" * 64),
                      device.remove_fixture_directory):
        with pytest.raises(HarnessError) as error:
            operation(path)
        assert error.value.code == "invalid_remote_path"


@pytest.mark.parametrize("roots", [
    ROOT, {ROOT}, [None], ["/int/apps_data/hw_verify_public_app"], [ROOT + "/"],
    [ROOT + "/child"], [ROOT + "\x00"], [ROOT + "-suffix"], [ROOT + "é"],
    ["/ext/apps_data/hw_verify_"], ["/ext/apps_data/hw_verify_" + "a" * 55],
])
def test_root_configuration_rejects_noncanonical_roots(tmp_path, roots):
    with pytest.raises(HarnessError) as error:
        Device(None, tmp_path, fixture_roots=roots)
    assert error.value.code == "invalid_fixture_roots"


def test_default_and_empty_allowlists_are_isolated(tmp_path):
    device, wire = fixture_device(tmp_path)
    assert_fixture_rejected(device, ROOT)
    assert wire.writes == []
    disabled, disabled_wire = configured_device(tmp_path, roots=[])
    assert_fixture_rejected(disabled, NORMAL)
    assert disabled_wire.writes == []


@pytest.mark.parametrize("path", [
    NORMAL, OTHER, ROOT + "_suffix", ROOT.upper(), ROOT + "/../hw_verify_other_2",
    ROOT + "//file", ROOT + "/sub/.. ", ROOT + "\\file", ROOT + "/file.",
    "/ext/apps_data", ROOT + "/" + ("a" * 64 + "/") * 4 + "file",
])
def test_configured_allowlist_blocks_foreign_paths_before_rpc(tmp_path, path):
    device, wire = configured_device(tmp_path)
    assert_fixture_rejected(device, path)
    assert wire.writes == []


def test_configured_roots_support_fixture_io_and_copy_caller_list(tmp_path):
    roots = [ROOT, OTHER]
    content = b"test fixture"
    device, wire = configured_device(
        tmp_path, rpc.encode(1, rpc.STORAGE_LIST_RESPONSE, entry("save.bin")),
        missing(2), rpc.encode(3, rpc.EMPTY), stat(4, len(content)), read(5, content),
        stat(6, len(content)), read(7, content),
        stat(8, len(content)), read(9, content), rpc.encode(10, rpc.EMPTY), missing(11),
        roots=roots,
    )
    roots[:] = [NORMAL]
    assert_fixture_rejected(device, NORMAL)
    assert device.list_fixture(OTHER)["entries"][0]["name"] == "save.bin"
    path = ROOT + "/child/save.bin"
    expected = hashlib.sha256(content).hexdigest()
    assert device.write_new_fixture(path, content)["sha256"] == expected
    assert device.read_fixture(path)["sha256"] == expected
    assert device.remove_fixture_file(path, expected)["removed"]
    for request in map(decode_write, wire.writes[1:]):
        assert rpc.fields(request[list(request)[-1]])[1] == path.encode()


def test_remove_empty_directory_checks_type_listing_and_absence(tmp_path):
    device, wire = configured_device(
        tmp_path, stat(1, directory=True), EMPTY_LIST, rpc.encode(3, rpc.EMPTY), missing(4), missing(5),
    )
    receipt = device.remove_fixture_directory(ROOT)
    assert receipt["status"] == "ok" and receipt["verified_absent"] and receipt["removed"]
    assert receipt["remote_path"] == ROOT and receipt["command_id"] == 3 and receipt["rpc_status"] == 0
    repeat = device.remove_fixture_directory(ROOT)
    assert repeat["status"] == "ok" and repeat["verified_absent"] and not repeat["removed"]
    messages = list(map(decode_write, wire.writes))
    assert [list(message)[-1] for message in messages] == [24, 7, 12, 24, 24]
    assert rpc.fields(messages[2][rpc.STORAGE_DELETE]) == {1: ROOT.encode(), 2: 0}


@pytest.mark.parametrize("directory, expected_code", [
    (False, "fixture_not_directory"), (True, "fixture_directory_not_empty"),
])
def test_remove_directory_preserves_files_and_nonempty_directories(tmp_path, directory, expected_code):
    listing = rpc.encode(2, rpc.STORAGE_LIST_RESPONSE, entry("child", directory=True), has_next=True)
    device, wire = configured_device(
        tmp_path, stat(1, directory=directory), listing, EMPTY_LIST,
    )
    with pytest.raises(HarnessError) as error:
        device.remove_fixture_directory(ROOT)
    assert error.value.code == expected_code
    assert [list(decode_write(frame))[-1] for frame in wire.writes] == ([24, 7] if directory else [24])


def test_remove_directory_refuses_listing_failure(tmp_path):
    device, wire = configured_device(tmp_path, stat(1, directory=True), missing(2))
    with pytest.raises(HarnessError) as error:
        device.remove_fixture_directory(ROOT)
    assert error.value.code == "rpc_status"
    assert [list(decode_write(frame))[-1] for frame in wire.writes] == [24, 7]


def test_remove_directory_refuses_to_report_success_if_path_remains(tmp_path):
    device, _ = configured_device(
        tmp_path, stat(1, directory=True), EMPTY_LIST, rpc.encode(3, rpc.EMPTY), stat(4, directory=True),
    )
    with pytest.raises(HarnessError) as error:
        device.remove_fixture_directory(ROOT)
    assert error.value.code == "fixture_remove_unverified"


def test_remove_directory_requires_pinned_firmware_before_rpc(tmp_path):
    device, wire = configured_device(tmp_path)
    device._identity["firmware.commit.dirty"] = "true"
    with pytest.raises(HarnessError) as error:
        device.remove_fixture_directory(ROOT)
    assert error.value.code == "firmware_mismatch"
    assert wire.writes == []


def test_configured_fixture_roots_do_not_change_uninstall_allowlist(tmp_path):
    device, wire = configured_device(tmp_path, missing(1), roots=[])
    idle(device)
    with pytest.raises(HarnessError) as error:
        device.uninstall(ROOT + "/app.fap", "0" * 64)
    assert error.value.code == "invalid_remote_path"
    path = "/ext/apps/Tools/hw_verify_public_app.fap"
    receipt = device.uninstall(path, "0" * 64)
    assert receipt["verified_absent"]
    assert rpc.fields(decode_write(wire.writes[0])[rpc.STORAGE_STAT_REQUEST]) == {1: path.encode()}
