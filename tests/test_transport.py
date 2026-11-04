from types import SimpleNamespace

import pytest

from flipper_hardware import HarnessError, transport


def port(device, *, serial_number="flip_test", name="Flipper Test"):
    return SimpleNamespace(
        device=device, description=name, product=name, manufacturer=None,
        vid=0x0483, pid=0x5740, serial_number=serial_number, location="test-location",
    )


def test_discover_deduplicates_callout_and_dialin_and_ignores_unrelated(monkeypatch):
    ports = [
        port("/dev/cu.usbmodemflip_test"), port("/dev/tty.usbmodemflip_test"),
        port("/dev/cu.unrelated", serial_number="unrelated", name="Other device"),
    ]
    monkeypatch.setattr(transport.list_ports, "comports", lambda **kwargs: ports)
    result = transport.discover_devices()
    assert len(result) == 1
    assert result[0]["port"] == "/dev/cu.usbmodemflip_test"
    assert set(result[0]["aliases"]) == {item.device for item in ports[:2]}


def test_owner_probe_refuses_existing_owner_and_unknown_results(monkeypatch):
    monkeypatch.setattr(transport.shutil, "which", lambda name: "/usr/sbin/lsof")

    def response(returncode, stdout, stderr):
        monkeypatch.setattr(transport.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(
            returncode=returncode, stdout=stdout, stderr=stderr,
        ))

    response(0, "p123\ncqFlipper\nf5\n", "")
    with pytest.raises(HarnessError) as error:
        transport._check_owners(["/dev/test"])
    assert error.value.code == "device_busy"
    assert error.value.details["owners"] == [{"pid": 123, "command": "qFlipper"}]
    assert transport._check_owners(["/dev/test"], ignore_pid=123) == "lsof_clear"

    response(1, "", "permission denied")
    with pytest.raises(HarnessError) as error:
        transport._check_owners(["/dev/test"])
    assert error.value.code == "owner_unknown"
    monkeypatch.setattr(transport.shutil, "which", lambda name: None)
    with pytest.raises(HarnessError) as error:
        transport._check_owners(["/dev/test"])
    assert error.value.code == "owner_unknown"


def test_same_device_lock_fails_before_opening_serial(monkeypatch, tmp_path):
    import fcntl
    import hashlib
    import os

    ports = [port("/dev/cu.usbmodemflip_test"), port("/dev/tty.usbmodemflip_test")]
    monkeypatch.setattr(transport.list_ports, "comports", lambda **kwargs: ports)
    monkeypatch.setattr(transport.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(transport.serial, "Serial", lambda **kwargs: pytest.fail("serial opened despite lock"))
    device = transport.discover_devices()[0]
    lock_dir = tmp_path / f"flipper-hardware-{os.getuid()}"
    lock_dir.mkdir(mode=0o700)
    key = hashlib.sha256(device["identity"].encode()).hexdigest()
    with (lock_dir / key).open("wb") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(HarnessError) as error:
            with transport.SerialLease("/dev/tty.usbmodemflip_test"):
                pytest.fail("serial lease unexpectedly acquired")
        assert error.value.code == "device_busy"
