import hashlib

import pytest

from flipper_hardware import HarnessError, rpc
from test_fixture_storage import fixture_device, stat, read, missing
from test_rpc import decode_write

PATH = "/ext/apps/Tools/hw_verify_coach_base.fap"
DATA = b"known installed bytes"
DIGEST = hashlib.sha256(DATA).hexdigest()


def idle(device):
    device.command = lambda name: {"parsed": {"application": None}}


def test_uninstall_checks_hash_and_verifies_nonrecursive_delete(tmp_path):
    device, wire = fixture_device(tmp_path, stat(1, len(DATA)), read(2, DATA),
                                  rpc.encode(3, rpc.EMPTY), missing(4))
    idle(device)
    result = device.uninstall(PATH, DIGEST)
    assert result["removed"] and result["verified_absent"]
    assert result["observed_before"]["sha256"] == DIGEST
    assert rpc.fields(decode_write(wire.writes[2])[12]) == {1: PATH.encode(), 2: 0}


def test_uninstall_refuses_changed_bytes(tmp_path):
    device, wire = fixture_device(tmp_path, stat(1, len(DATA)), read(2, DATA))
    idle(device)
    with pytest.raises(HarnessError) as exc:
        device.uninstall(PATH, "0" * 64)
    assert exc.value.code == "uninstall_hash_mismatch"
    assert len(wire.writes) == 2


def test_uninstall_refuses_busy_loader(tmp_path):
    device, wire = fixture_device(tmp_path)
    device.command = lambda name: {"parsed": {"application": "User app"}}
    with pytest.raises(HarnessError) as exc:
        device.uninstall(PATH, DIGEST)
    assert exc.value.code == "app_busy"
    assert not wire.writes


def test_uninstall_refuses_foreign_path_and_firmware(tmp_path):
    device, wire = fixture_device(tmp_path)
    with pytest.raises(HarnessError):
        device.uninstall("/ext/apps/Tools/coach_watch.fap", DIGEST)
    device._identity["firmware.commit.dirty"] = "true"
    with pytest.raises(HarnessError) as exc:
        device.uninstall(PATH, DIGEST)
    assert exc.value.code == "firmware_mismatch"
    assert not wire.writes


def test_uninstall_absent_is_idempotent(tmp_path):
    device, wire = fixture_device(tmp_path, missing(1))
    idle(device)
    result = device.uninstall(PATH, DIGEST)
    assert result["verified_absent"] and not result["removed"]
    assert len(wire.writes) == 1


def test_uninstall_refuses_directory_and_detects_failed_removal(tmp_path):
    device, wire = fixture_device(tmp_path, stat(1, directory=True))
    idle(device)
    with pytest.raises(HarnessError) as exc:
        device.uninstall(PATH, DIGEST)
    assert exc.value.code == "invalid_fap"
    assert len(wire.writes) == 1
    device, _ = fixture_device(tmp_path, stat(1, len(DATA)), read(2, DATA),
                               rpc.encode(3, rpc.EMPTY), stat(4, len(DATA)))
    idle(device)
    with pytest.raises(HarnessError) as exc:
        device.uninstall(PATH, DIGEST)
    assert exc.value.code == "uninstall_unverified"
