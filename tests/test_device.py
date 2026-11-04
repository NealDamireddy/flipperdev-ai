from collections import deque
import hashlib
import json
import struct
from pathlib import Path
from time import monotonic, sleep

from PIL import Image
import pytest

from flipper_hardware import HarnessError, rpc
from flipper_hardware import device as backend


INFO = (
    "hardware.model: Flipper Zero\r\nfirmware.origin.fork: Official\r\nfirmware.version: 1.5.1\r\n"
    "firmware.commit.hash: 9e810dc3\r\nfirmware.commit.dirty: false\r\n"
    "firmware.api.major: 88\r\nfirmware.api.minor: 2\r\n"
    "protobuf.version.major: 0\r\nprotobuf.version.minor: 25"
).encode()


def fap_fixture():
    data = bytearray(1104)
    data[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<H", data, 18, 40)
    struct.pack_into("<I", data, 32, 52)
    struct.pack_into("<HHH", data, 46, 40, 3, 1)
    struct.pack_into("<II", data, 52 + 40 + 16, 172, 18)
    struct.pack_into("<IIIIII", data, 52 + 80, 1, 1, 0, 0, 192, 85)
    data[172:182] = b"\0.fapmeta\0"
    struct.pack_into("<II", data, 192, 0x52474448, 1)
    data[212:229] = b"HW Verify Counter"
    return bytes(data)


class DeviceWire:
    port = "/dev/mock-flipper"

    def __init__(self):
        self.reads = deque([b"Flipper ready\r\n>:", b" "])
        self.writes = []
        self.closed = False
        self.responses = {}
        self.uploaded = bytearray()
        self.running = None
        self.launched_name = "HW Verify Counter"
        self.pressed = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.closed = True

    def read(self, size, deadline):
        if self.reads:
            return self.reads.popleft()
        sleep(max(0, deadline - monotonic()))
        return b""

    def cli(self, data, output):
        self.reads.append(data + b"\n" + output + backend.PROMPT)

    def write(self, data, deadline):
        self.writes.append(data)
        if data in self.responses:
            self.reads.extend(self.responses[data])
        elif data == b"\x03":
            self.reads.append(b"^C" + backend.PROMPT)
        elif data == b"\x00":
            self.reads.append(backend.PROMPT)
        elif data == b"info device\r":
            self.cli(data, INFO)
        elif data == b"loader info\r":
            output = b"No application is running" if not self.running else f'Application "{self.running}" is running'.encode()
            self.cli(data, output)
        elif data == b"loader close\r":
            self.cli(data, f'Application "{self.running}" has to be closed manually'.encode())
        elif data == b"start_rpc_session\r":
            self.reads.append(backend.RPC_ECHO)
        else:
            self._rpc(data)

    def _rpc(self, data):
        _, start = rpc._varint(data, 0, 5)
        message = rpc.fields(data[start:])
        tag = list(message)[-1]
        fields = rpc.fields(message[tag])
        expected = rpc.EMPTY
        payload = b""
        if tag == rpc.PING_REQUEST:
            expected, payload = rpc.PING_RESPONSE, message[tag]
        elif tag == rpc.VERSION_REQUEST:
            expected, payload = rpc.VERSION_RESPONSE, rpc.uint(2, 25)
        elif tag == rpc.STORAGE_WRITE:
            self.uploaded.extend(rpc.fields(fields[2])[4])
            if message[3]:
                return
        elif tag == rpc.STORAGE_MD5_REQUEST:
            expected = rpc.STORAGE_MD5_RESPONSE
            payload = rpc.blob(1, hashlib.md5(self.uploaded, usedforsecurity=False).hexdigest().encode())
        elif tag == rpc.STORAGE_READ_REQUEST:
            for offset in range(0, len(self.uploaded), 512):
                chunk = bytes(self.uploaded[offset:offset + 512])
                self.reads.append(rpc.encode(message[1], rpc.STORAGE_READ_RESPONSE, rpc.blob(1, rpc.blob(4, chunk)),
                                             has_next=offset + 512 < len(self.uploaded)))
            return
        elif tag == rpc.APP_START:
            assert list(fields) == [1]
            self.running = self.launched_name
        elif tag == rpc.GUI_INPUT:
            self.pressed.append((fields[1], fields[2]))
            if self.pressed[-1] == (rpc.KEYS["back"], rpc.EVENTS["short"]):
                self.running = None
        self.reads.append(rpc.encode(message[1], expected, payload))
        if tag == rpc.SCREEN_START:
            raw = bytearray(1024)
            raw[129] = 2
            self.reads.append(rpc.encode(0, rpc.SCREEN_FRAME, rpc.blob(1, raw)))


@pytest.fixture
def wire(monkeypatch):
    fake = DeviceWire()
    monkeypatch.setattr(backend, "SerialLease", lambda port: fake)
    return fake


def test_cli_accepts_actual_single_crlf_help_prompt(wire, tmp_path):
    raw = (Path(__file__).resolve().parents[1] / "evidence/live_reconnected_cli/help.txt").read_bytes()
    wire.responses[b"help\r"] = [raw[:-3], raw[-3:]]
    with backend.Device(None, tmp_path, 0.1) as device:
        result = device.command("help")
        assert result["raw"]["sha256"] == hashlib.sha256(raw).hexdigest()
        assert "free_blocks" in result["output"]
    assert wire.closed


def test_cli_timeout_cancels_and_releases(wire, tmp_path):
    wire.responses[b"free\r"] = [b"partial"]
    with pytest.raises(HarnessError) as error:
        with backend.Device(None, tmp_path, 0.01) as device:
            device.command("free")
    assert error.value.code == "timeout"
    assert Path(error.value.details["raw"]["path"]).read_bytes() == b"partial"
    assert wire.writes[-1] == b"\x03"
    assert wire.closed


def test_capture_logs_cancels_and_allows_followup(wire, tmp_path):
    wire.responses[b"log debug\r"] = [
        b"log debug\r\nCurrent log level: debug\r\nPress CTRL+C to stop...\r\nDebug sample\r\n",
    ]
    with backend.Device(None, tmp_path, 0.1) as device:
        assert device.capture_logs(seconds=0.01)["output"].endswith("Debug sample")
        assert device.command("loader info")["parsed"]["application"] is None
    assert b"\x03" in wire.writes


def test_log_cancel_timeout_serializes_primary_and_cleanup_evidence(wire, tmp_path):
    banner = b"log debug\r\nCurrent log level: debug\r\nPress CTRL+C to stop...\r\n"
    wire.responses[b"log debug\r"] = [banner]
    wire.responses[b"\x03"] = []
    device = backend.Device(None, tmp_path, 0.05)
    with pytest.raises(HarnessError) as error:
        with device:
            device.capture_logs(seconds=0.01)

    report = json.loads(json.dumps({
        "error": error.value.as_dict(),
        "cleanup_errors": device.cleanup_errors,
        "session_events": device.session_events,
    }))
    primary = report["error"]
    assert primary["code"] == "timeout"
    assert primary["message"] == "Timed out waiting for CLI boundary"
    assert Path(primary["details"]["raw"]["path"]).read_bytes() == b""
    assert Path(primary["details"]["capture_raw"]["path"]).read_bytes() == banner
    cleanup, = report["cleanup_errors"]
    assert primary["details"]["cleanup_errors"] == [cleanup]
    assert cleanup["details"]["capture_raw"] == primary["details"]["capture_raw"]
    assert "cleanup_errors" not in cleanup["details"]
    assert report["session_events"][-1]["previous_mode"] == "cli_unconfirmed"
    assert wire.writes == [b"log debug\r", b"\x03"]
    assert wire.closed


def test_screenshot_rpc_roundtrip_and_screen_packing(wire, tmp_path):
    screenshot = tmp_path / "frame.png"
    with backend.Device(None, tmp_path, 0.1) as device:
        result = device.screenshot(screenshot)
        assert result["width"] == 128
        assert result["height"] == 64
        assert device.command("loader info")["parsed"]["application"] is None
        assert [event["event"] for event in device.session_events][-2:] == ["cli_to_rpc", "rpc_to_cli"]
        assert device.session_events[-1]["nul_wake_retries"] == 0
    with Image.open(screenshot) as image:
        assert image.getpixel((1, 9)) == 0
        assert image.getpixel((1, 8)) == 255
    assert wire.writes.count(b"\x00") == 1
    assert wire.closed


def test_rpc_return_retries_nul_if_first_wake_reaches_rpc_decoder(wire, tmp_path, monkeypatch):
    decode_error = b"\x04\x10\x02\x22\x00"
    write = wire.write

    def race(data, deadline):
        if data != b"\x00":
            return write(data, deadline)
        wire.writes.append(data)
        if wire.writes.count(data) == 1:
            wire.reads.append(decode_error)
        else:
            wire.reads.extend([backend.PROMPT[:2], backend.PROMPT[2:]])

    monkeypatch.setattr(wire, "write", race)
    with backend.Device(None, tmp_path, 0.5) as device:
        device.screenshot(tmp_path / "frame.png")
        assert device.command("loader info")["parsed"]["application"] is None
        transition, = [event for event in device.session_events if event["event"] == "rpc_to_cli"]
        assert transition["nul_wake_retries"] == 1
        assert Path(transition["raw"]["path"]).read_bytes() == decode_error + backend.PROMPT
    stop = rpc.encode(5, rpc.STOP_SESSION)
    assert wire.writes[-4:] == [stop, b"\x00", b"\x00", b"loader info\r"]


def test_rpc_return_fails_closed_after_bounded_wakes(wire, tmp_path):
    decode_error = b"\x04\x10\x02\x22\x00"
    wire.responses[b"\x00"] = [decode_error]
    with backend.Device(None, tmp_path, 0.1) as device:
        device.screenshot(tmp_path / "frame.png")
        with pytest.raises(HarnessError) as error:
            device.command("loader info")
        assert error.value.code == "timeout"
        assert error.value.details["nul_wake_retries"] == 1
        assert Path(error.value.details["raw"]["path"]).read_bytes() == decode_error * 2
        assert device._mode == "unknown"
    assert wire.writes[-3:] == [rpc.encode(5, rpc.STOP_SESSION), b"\x00", b"\x00"]


def test_rpc_return_never_sends_wake_without_matched_stop_ack(wire, tmp_path):
    stop = rpc.encode(5, rpc.STOP_SESSION)
    wire.responses[stop] = [rpc.encode(6, rpc.EMPTY)]
    with backend.Device(None, tmp_path, 0.1) as device:
        device.screenshot(tmp_path / "frame.png")
        with pytest.raises(HarnessError) as error:
            device.command("loader info")
        assert error.value.code == "rpc_command_id"
        assert device._mode == "unknown"
    assert wire.writes[-1] == stop


@pytest.mark.parametrize("orientation,position", [(0, (1, 9)), (1, (126, 54)), (2, (54, 1)), (3, (9, 126))])
def test_screen_orientation(orientation, position, tmp_path):
    raw = bytearray(1024)
    raw[129] = 2
    png, size = backend._screen_png(raw, orientation)
    filename = tmp_path / "frame.png"
    filename.write_bytes(png)
    with Image.open(filename) as image:
        assert image.size == size
        assert image.getpixel(position) == 0


def test_install_launch_and_owned_cleanup(wire, tmp_path):
    source = tmp_path / "app.fap"
    data = fap_fixture()
    source.write_bytes(data)
    remote = "/ext/apps/Tools/hw_verify_counter.fap"
    with backend.Device(None, tmp_path, 0.1) as device:
        assert device.install(source, remote)["remote_md5"] == hashlib.md5(data, usedforsecurity=False).hexdigest()
        assert device.launch(remote)["application"] == "HW Verify Counter"
        assert device.press("ok")["events"][1]["event"] == "short"
    assert wire.uploaded == data
    assert wire.running is None
    assert wire.pressed == [(4, 0), (4, 2), (4, 1), (5, 0), (5, 2), (5, 1)]
    assert wire.closed


@pytest.mark.parametrize("remote", [
    "/ext/apps/Tools/hw_verify_../x.fap", "/ext/apps/Tools/hw_verify_x.fap\rloader close",
    "/ext/apps/Tools/hardware_harness/a.fap\x00", "/ext/apps/Tools/unrelated.fap",
])
def test_remote_validation_before_any_io(wire, tmp_path, remote):
    device = backend.Device(None, tmp_path)
    for action in (lambda: device.launch(remote), lambda: device.install(tmp_path / "app.fap", remote)):
        with pytest.raises(HarnessError) as error:
            action()
        assert error.value.code == "invalid_remote_path"
    assert not wire.writes


def test_mismatched_firmware_refuses_input_before_rpc(wire, tmp_path):
    wire.responses[b"info device\r"] = [
        b"info device\r\n" + INFO.replace(b"Official", b"Momentum") + backend.PROMPT,
    ]
    with pytest.raises(HarnessError) as error:
        with backend.Device(None, tmp_path, 0.1) as device:
            device.press("ok")
    assert error.value.code == "firmware_mismatch"
    assert wire.writes == [b"info device\r"]


def test_launch_never_closes_existing_application(wire, tmp_path):
    wire.running = "Storage"
    with pytest.raises(HarnessError) as error:
        with backend.Device(None, tmp_path, 0.1) as device:
            device.launch("/ext/apps/Tools/hw_verify_counter.fap")
    assert error.value.code == "app_busy"
    assert wire.running == "Storage"
    assert b"loader close\r" not in wire.writes

def test_launch_from_prior_install_reads_manifest_before_claiming_ownership(wire, tmp_path):
    wire.uploaded.extend(fap_fixture())
    with backend.Device(None, tmp_path, 0.1) as device:
        receipt = device.launch("/ext/apps/Tools/hw_verify_counter.fap")
        assert receipt["application"] == "HW Verify Counter"
        assert receipt["installed_this_session"] is False
    assert wire.running is None


def test_post_ack_wrong_app_is_never_closed(wire, tmp_path):
    wire.uploaded.extend(fap_fixture())
    wire.launched_name = "Storage"
    with pytest.raises(HarnessError) as error:
        with backend.Device(None, tmp_path, 0.1) as device:
            device.launch("/ext/apps/Tools/hw_verify_counter.fap")
    assert error.value.code == "app_ownership"
    assert wire.running == "Storage"
    assert b"loader close\r" not in wire.writes
