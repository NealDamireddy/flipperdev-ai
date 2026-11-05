"""Fail-closed behavior exercised without opening physical hardware."""

import json

import pytest


def help_step(step_id="diagnostic"):
    return {"id": step_id, "action": "command", "args": {"name": "help"}}


def help_case():
    return {
        "version": 1,
        "name": "Independent review",
        "steps": [help_step()],
        "assertions": [
            {"step": "diagnostic", "check": "output_contains", "expected": "loader"}
        ],
    }


def write_case(tmp_path, case):
    path = tmp_path / "case.json"
    path.write_text(case if isinstance(case, str) else json.dumps(case), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "invalid_tail",
    [
        {"id": "bad", "action": "command", "args": {"name": "help\rloader close"}},
        {"id": "bad", "action": "command", "args": {"name": "help", "timeout": True}},
        {"id": "bad", "action": "unknown", "args": {}},
    ],
)
def test_invalid_later_step_never_opens_device(tmp_path, invalid_tail):
    from flipper_hardware.runner import run_case

    case = help_case()
    case["steps"].append(invalid_tail)
    opens = []

    def factory(*args, **kwargs):
        opens.append((args, kwargs))
        raise RuntimeError("Unexpected device access")

    result = run_case(write_case(tmp_path, case), tmp_path / "evidence", device_factory=factory)
    assert result["status"] == "ERROR"
    assert not opens


@pytest.mark.parametrize(
    "invalid_json",
    [
        '{"version":2,' + json.dumps(help_case())[1:],
        json.dumps(help_case()).replace('"expected": "loader"', '"expected": NaN'),
    ],
)
def test_nonstandard_or_ambiguous_json_never_opens_device(tmp_path, invalid_json):
    from flipper_hardware.runner import run_case

    opens = []

    def factory(*args, **kwargs):
        opens.append((args, kwargs))
        raise RuntimeError("Unexpected device access")

    result = run_case(
        write_case(tmp_path, invalid_json), tmp_path / "evidence", device_factory=factory
    )
    assert result["status"] == "ERROR"
    assert not opens


class DiagnosticDevice:
    def __init__(self, port, evidence_dir, timeout=5):
        self.cleanup_errors = []
        self.commands = []

    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False

    def probe(self):
        return {"status": "ok", "identity": {"firmware.version": "1.5.1"}}

    def command(self, name):
        self.commands.append(name)
        return {"status": "ok", "output": "loader\r\nfree"}


@pytest.mark.parametrize(
    ("assertions", "expected_status"),
    [
        ([{"step": "diagnostic", "check": "output_contains", "expected": "loader"}], "PASS"),
        ([{"step": "diagnostic", "check": "output_contains", "expected": "absent"}], "FAIL"),
        ([], "OBSERVATION"),
    ],
)
def test_scenario_status_depends_on_explicit_assertions(tmp_path, assertions, expected_status):
    from flipper_hardware.runner import run_case

    case = help_case()
    case["assertions"] = assertions
    opened = []

    def factory(*args, **kwargs):
        device = DiagnosticDevice(*args, **kwargs)
        opened.append(device)
        return device

    result = run_case(write_case(tmp_path, case), tmp_path / "evidence", device_factory=factory)
    assert result["status"] == expected_status
    assert len(opened) == 1
    assert opened[0].commands == ["help"]


def test_error_status_cannot_pass_matching_text_assertion(tmp_path):
    from flipper_hardware.runner import run_case

    class TimedOutDevice(DiagnosticDevice):
        def command(self, name):
            return {"status": "timeout", "output": "loader"}

    result = run_case(
        write_case(tmp_path, help_case()),
        tmp_path / "evidence",
        device_factory=TimedOutDevice,
    )
    assert result["status"] == "ERROR"


def wire_varint(value):
    encoded = bytearray()
    while value >= 0x80:
        encoded.append((value & 0x7F) | 0x80)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def wire_bytes(field, content):
    return wire_varint(field << 3 | 2) + wire_varint(len(content)) + content


def wire_packet(command_id, tag, content=b"", *, status=0, has_next=False):
    fields = bytearray()
    if command_id:
        fields += b"\x08" + wire_varint(command_id)
    if status:
        fields += b"\x10" + wire_varint(status)
    if has_next:
        fields += b"\x18\x01"
    fields += wire_bytes(tag, content)
    return wire_varint(len(fields)) + fields


def read_wire_varint(packet, start):
    value = 0
    for offset in range(start, len(packet)):
        byte = packet[offset]
        value |= (byte & 0x7F) << (7 * (offset - start))
        if byte < 0x80:
            return value, offset + 1
    raise AssertionError("Unterminated request varint")


def wire_outgoing_packet(packet):
    """Decode outgoing fields independently of the production encoder."""
    length, offset = read_wire_varint(packet, 0)
    assert length == len(packet) - offset
    scalars = {}
    while offset < len(packet):
        key, offset = read_wire_varint(packet, offset)
        field, wire_type = divmod(key, 8)
        value, offset = read_wire_varint(packet, offset)
        if wire_type == 0:
            scalars[field] = value
            continue
        assert wire_type == 2 and len(packet) - offset == value
        return scalars[1], field, packet[offset:]
    raise AssertionError("Request did not include a message body")


class FragmentingWire:
    def __init__(self, on_write):
        self.on_write = on_write
        self.pending = bytearray()
        self.requests = []
        self.read_sizes = []

    def write(self, data, deadline):
        request = wire_outgoing_packet(data)
        self.requests.append(request)
        self.pending.extend(self.on_write(*request))
        return len(data)

    def read(self, size, deadline):
        self.read_sizes.append(size)
        size = min(size, len(self.pending), 3)
        if not size:
            return b""
        result = bytes(self.pending[:size])
        del self.pending[:size]
        return result


def test_rpc_ignores_broadcast_before_matching_ack():
    from flipper_hardware.rpc import Rpc

    def respond(command_id, tag, payload):
        broadcast = wire_packet(0, 22, wire_bytes(1, bytes(1024)))
        return broadcast + wire_packet(command_id, 4)

    transport = FragmentingWire(respond)
    result = Rpc(transport, 0.25).request(20)
    assert result.command_id == transport.requests[0][0]
    assert result.status == 0
    assert not transport.pending


def test_rpc_wrong_command_id_cannot_acknowledge_current_request():
    from flipper_hardware.errors import HarnessError
    from flipper_hardware.rpc import Rpc

    transport = FragmentingWire(lambda command_id, *_: wire_packet(command_id + 5, 4))
    with pytest.raises(HarnessError) as error:
        Rpc(transport, 0.02).request(20)
    assert error.value.code == "rpc_command_id"


@pytest.mark.parametrize(
    ("response", "error_code"),
    [
        (wire_varint(1048576), "rpc_frame_size"),
        (b"\x80" * 5, "rpc_decode"),
        (b"\x0a\x08\x01", "timeout"),
        (b"\x03\x08\x01\x80", "rpc_decode"),
    ],
)
def test_rpc_invalid_or_truncated_frame_fails_bounded(response, error_code):
    from time import monotonic

    from flipper_hardware.errors import HarnessError
    from flipper_hardware.rpc import Rpc

    transport = FragmentingWire(lambda *_: response)
    started = monotonic()
    with pytest.raises(HarnessError) as error:
        Rpc(transport, 0.02).request(20)
    assert error.value.code == error_code
    assert monotonic() - started < 1


def test_rpc_matching_error_status_is_not_success():
    from flipper_hardware.errors import HarnessError
    from flipper_hardware.rpc import Rpc

    transport = FragmentingWire(lambda command_id, *_: wire_packet(command_id, 4, status=3))
    with pytest.raises(HarnessError) as error:
        Rpc(transport, 0.02).request(20)
    assert error.value.code == "rpc_status"
    assert error.value.details["rpc_status"] == 3


@pytest.mark.parametrize("frame_command_id", [0, 17])
def test_rpc_screenshot_requires_post_ack_broadcast_and_stops_stream(frame_command_id):
    from flipper_hardware.errors import HarnessError
    from flipper_hardware.rpc import Rpc

    stale, fresh = (bytes([value]) * 1024 for value in (0x11, 0x33))

    def respond(command_id, tag, payload):
        if tag == 20:
            return b"".join(
                [
                    wire_packet(0, 22, wire_bytes(1, stale)),
                    wire_packet(command_id, 4),
                    wire_packet(frame_command_id, 22, wire_bytes(1, fresh)),
                ]
            )
        assert tag == 21
        return wire_packet(command_id, 4)

    transport = FragmentingWire(respond)
    rpc = Rpc(transport, 0.25)
    if frame_command_id == 0:
        data, orientation = rpc.screenshot()
        assert data == fresh
        assert orientation == 0
    else:
        with pytest.raises(HarnessError) as error:
            rpc.screenshot()
        assert error.value.code == "rpc_screen_frame"
    assert [tag for _, tag, _ in transport.requests] == [20, 21]


@pytest.fixture
def mock_serial_discovery(monkeypatch, tmp_path):
    import fcntl
    from types import SimpleNamespace

    from flipper_hardware import transport

    base = dict(
        description="Flipper Zero",
        manufacturer="Flipper Devices",
        product="Flipper Zero",
        serial_number="synthetic-flipper",
        location="virtual",
        vid=0x0483,
        pid=0x5740,
    )
    ports = [
        SimpleNamespace(device="/dev/cu.usbmodemflip_fake", **base),
        SimpleNamespace(device="/dev/tty.usbmodemflip_fake", **base),
    ]
    monkeypatch.setattr(transport.list_ports, "comports", lambda **_: ports)
    monkeypatch.setattr(transport.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(fcntl, "ioctl", lambda *_: None)
    return transport


def test_transport_aliases_share_one_lease_and_release_after_error(
    mock_serial_discovery, monkeypatch
):
    from flipper_hardware.errors import HarnessError

    transport = mock_serial_discovery
    opened = []

    class FakeSerial:
        def __init__(self, **kwargs):
            self.is_open = False

        def open(self):
            self.is_open = True
            opened.append(self)

        def fileno(self):
            return -1

        def close(self):
            self.is_open = False

    monkeypatch.setattr(transport, "_check_owners", lambda *_, **__: "lsof_clear")
    monkeypatch.setattr(transport.serial, "Serial", FakeSerial)

    with pytest.raises(RuntimeError, match="script error"):
        with transport.SerialLease("/dev/cu.usbmodemflip_fake"):
            with pytest.raises(HarnessError) as blocked:
                with transport.SerialLease("/dev/tty.usbmodemflip_fake"):
                    pytest.fail("A second alias obtained the lease")
            assert blocked.value.code == "device_busy"
            assert len(opened) == 1
            raise RuntimeError("script error")

    assert not opened[0].is_open
    with transport.SerialLease("/dev/tty.usbmodemflip_fake"):
        assert len(opened) == 2


@pytest.mark.parametrize("owner_probe", ["external owner", "unavailable"])
def test_transport_refuses_external_or_unknown_owner_before_open(
    mock_serial_discovery, monkeypatch, owner_probe
):
    from types import SimpleNamespace

    from flipper_hardware.errors import HarnessError

    transport = mock_serial_discovery

    def serial_open(**kwargs):
        pytest.fail("The serial constructor ran without a clear existing-owner check")

    monkeypatch.setattr(transport.serial, "Serial", serial_open)
    if owner_probe == "external owner":
        monkeypatch.setattr(transport.shutil, "which", lambda _: "/mock/lsof")
        monkeypatch.setattr(
            transport.subprocess, "run",
            lambda *_, **__: SimpleNamespace(returncode=0, stdout="p4321\ncqFlipper\n", stderr=""),
        )
        expected = "device_busy"
    else:
        monkeypatch.setattr(transport.shutil, "which", lambda _: None)
        expected = "owner_unknown"

    with pytest.raises(HarnessError) as blocked:
        with transport.SerialLease(None):
            pytest.fail("Device was leased")
    assert blocked.value.code == expected


def test_runner_reports_sha256_for_original_case_and_raw_command_artifact(tmp_path):
    from hashlib import sha256

    from flipper_hardware.runner import run_case

    original_bytes = ("\n" + json.dumps(help_case(), indent=4) + "\n\n").encode()
    case_path = tmp_path / "case.json"
    case_path.write_bytes(original_bytes)
    raw_command = b"help\r\nloader\r\nfree\r\n\r\n>: "

    class EvidenceDevice(DiagnosticDevice):
        def __init__(self, port, evidence_dir, timeout=5):
            super().__init__(port, evidence_dir, timeout)
            self.evidence_dir = evidence_dir

        def command(self, name):
            (self.evidence_dir / "help.raw").write_bytes(raw_command)
            return super().command(name)

    evidence = tmp_path / "evidence"
    result = run_case(case_path, evidence, device_factory=EvidenceDevice)
    assert result["status"] == "PASS"
    saved_report = json.loads((evidence / "report.json").read_text())
    assert saved_report["case"]["sha256"] == sha256(original_bytes).hexdigest()
    assert (evidence / "case.json").read_bytes() == original_bytes
    for relative, content in (("case.json", original_bytes), ("help.raw", raw_command)):
        record = next(row for row in saved_report["artifacts"] if row["path"] == relative)
        assert record["sha256"] == sha256(content).hexdigest()
        assert record["size"] == len(content)
    assert saved_report["steps"][0]["artifacts"] == [
        row for row in saved_report["artifacts"] if row["path"] == "help.raw"
    ]
    assert saved_report["started"]["monotonic_ns"] <= saved_report["finished"]["monotonic_ns"]


def test_runner_rejects_empty_assertion_before_open(tmp_path):
    from flipper_hardware.runner import run_case

    case = help_case()
    case["assertions"][0]["expected"] = ""

    def factory(*args, **kwargs):
        pytest.fail("Device opened for a vacuous assertion")

    result = run_case(write_case(tmp_path, case), tmp_path / "evidence", device_factory=factory)
    assert result["status"] == "ERROR"


def test_module_cli_returns_json_and_nonzero_for_invalid_case(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys

    case = help_case()
    case["assertions"][0]["expected"] = ""
    case_path = write_case(tmp_path, case)
    evidence = tmp_path / "evidence"
    project = Path(__file__).resolve().parents[1]
    process = subprocess.run(
        [sys.executable, "-m", "flipper_hardware", "run-case", str(case_path),
         "--evidence-dir", str(evidence)],
        env={**os.environ, "PYTHONPATH": str(project / "src")},
        capture_output=True, text=True, timeout=5,
    )
    assert process.returncode == 2
    assert not process.stderr
    result = json.loads(process.stdout)
    assert result == json.loads((evidence / "report.json").read_text())
    assert result["status"] == "ERROR"
    assert "expected output" in result["error"]["message"]


@pytest.mark.parametrize(
    ("script", "expected_error"),
    [
        ("echo compiler failed; exit 17", "build_failed"),
        ("sleep 20", "build_timeout"),
        ("exit 0", "build_artifact_missing"),
    ],
)
def test_build_errors_never_reuse_stale_project_fap(tmp_path, script, expected_error):
    import platform

    from flipper_hardware.build import build_app

    project = tmp_path / "project"
    (project / "dist").mkdir(parents=True)
    (project / "application.fam").write_text("test manifest\n")
    (project / "dist" / "old.fap").write_bytes(b"\x7fELF" + bytes(52))

    sdk = tmp_path / "sdk"
    current = sdk / "current"
    (current / "scripts" / "ufbt").mkdir(parents=True)
    for relative in ("ufbt_state.json", "components.json", "scripts/ufbt/SConstruct"):
        (current / relative).write_text("{}")
    tool_bin = sdk / "toolchain" / f"{platform.machine()}-{platform.system().lower()}" / "bin"
    tool_bin.mkdir(parents=True)
    for name in ("python3", "arm-none-eabi-gcc"):
        executable = tool_bin / name
        executable.write_text("#!/bin/sh\nexit 0\n")
        executable.chmod(0o700)

    builder = tmp_path / "ufbt"
    builder.write_text(f"#!/bin/sh\n{script}\n")
    builder.chmod(0o700)
    evidence = tmp_path / "evidence"
    timeout = 0.15 if expected_error == "build_timeout" else 2
    result = build_app(project, builder, sdk, evidence, timeout=timeout)
    assert result["status"] == "ERROR"
    assert result["verification"] == "not_run"
    assert result["error"]["code"] == expected_error
    assert not list(evidence.glob("*.fap"))
    if expected_error == "build_failed":
        assert result["returncode"] == 17
        assert "compiler failed" in (evidence / "build.log").read_text()


class ScriptedCliLease:
    def __init__(self, port, replies, initial=b"Flipper\r\n>: "):
        self.port = port or "/dev/mock-flipper"
        self.replies = replies
        self.pending = bytearray(initial)
        self.writes = []
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.closed = True

    def read(self, size, deadline):
        count = min(size, len(self.pending), 7)
        data = bytes(self.pending[:count])
        del self.pending[:count]
        return data

    def write(self, data, deadline):
        self.writes.append(data)
        reply = self.replies[data]
        if isinstance(reply, Exception):
            raise reply
        self.pending.extend(reply)


@pytest.mark.parametrize(
    ("command_reply", "error_code", "expected_writes"),
    [
        (b"help\r\nUnknown command\r\n\r\n>: ", "cli_command", [b"help\r"]),
        (b"help\r\nloader without a prompt", "timeout", [b"help\r", b"\x03"]),
    ],
)
def test_cli_error_or_incomplete_response_cannot_be_success(
    tmp_path, monkeypatch, command_reply, error_code, expected_writes
):
    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    lease = ScriptedCliLease(None, {b"help\r": command_reply, b"\x03": b"\r\n>: "})
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)

    with pytest.raises(HarnessError) as failure:
        with device.Device(None, tmp_path, timeout=0.025) as unit:
            unit.command("help")
    assert failure.value.code == error_code
    assert lease.writes == expected_writes
    assert lease.closed


def test_cli_logs_cancel_and_restore_prompt_before_next_command(tmp_path, monkeypatch):
    from flipper_hardware import device

    start = b"log debug\r\nCurrent log level: debug\r\nPress CTRL+C to stop...\r\n"
    lease = ScriptedCliLease(
        None,
        {b"log debug\r": start, b"\x03": b"\r\n>: ", b"help\r": b"help\r\nloader\r\n\r\n>: "},
    )
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)

    with device.Device(None, tmp_path, timeout=0.05) as unit:
        logs = unit.capture_logs(0.015)
        assert logs["status"] == "ok"
        assert unit.command("help")["output"] == "loader"
    assert lease.writes == [b"log debug\r", b"\x03", b"help\r"]
    assert lease.closed


def test_cli_logs_no_start_evidence_fails_even_if_cancel_restores_prompt(tmp_path, monkeypatch):
    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    lease = ScriptedCliLease(None, {b"log debug\r": b"", b"\x03": b"\r\n>: "})
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)

    with pytest.raises(HarnessError):
        with device.Device(None, tmp_path, timeout=0.05) as unit:
            unit.capture_logs(0.015)
    assert lease.writes == [b"log debug\r", b"\x03"]
    assert lease.closed


def test_transport_released_if_handshake_timeout_evidence_cannot_be_written(tmp_path, monkeypatch):
    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    lease = ScriptedCliLease(None, {}, initial=b"")
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)
    evidence_file = tmp_path / "not_a_directory"
    evidence_file.write_text("blocks artifact creation")

    with pytest.raises((HarnessError, OSError)):
        with device.Device(None, evidence_file, timeout=0.02):
            pytest.fail("Handshake cannot succeed with no serial data")
    assert lease.closed


def test_existing_storage_app_is_never_closed_or_replaced(tmp_path, monkeypatch):
    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    lease = ScriptedCliLease(
        None, {b"loader info\r": b'loader info\r\nApplication "Storage" is running\r\n\r\n>: '}
    )
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)
    monkeypatch.setattr(device.Device, "_check_target", lambda _: None)

    with pytest.raises(HarnessError) as failure:
        with device.Device(None, tmp_path, timeout=0.05) as unit:
            unit.launch("/ext/apps/Tools/hw_verify_counter.fap")
    assert failure.value.code == "app_busy"
    assert lease.writes == [b"loader info\r"]
    assert lease.closed


def test_failed_short_gesture_still_attempts_release(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    calls = []
    rejection = HarnessError("rpc_status", "button event rejected")

    def input_event(key, event):
        calls.append((key, event))
        if event == "short":
            raise rejection
        return SimpleNamespace(command_id=len(calls), status=0)

    monkeypatch.setattr(device.Device, "_check_target", lambda _: None)
    monkeypatch.setattr(device.Device, "_enter_rpc", lambda _: SimpleNamespace(input_event=input_event))

    with pytest.raises(HarnessError) as failure:
        device.Device(None, tmp_path).press("ok")
    assert failure.value is rejection
    assert calls == [("ok", "press"), ("ok", "short"), ("ok", "release")]


def test_runner_rejects_invalid_backend_path_before_claim(tmp_path):
    from flipper_hardware.runner import run_case

    case = help_case()
    case["steps"].append(
        {
            "id": "bad_remote",
            "action": "launch",
            "args": {"remote": "/ext/apps/Tools/hw_verify__counter.fap"},
        }
    )

    def factory(*args, **kwargs):
        pytest.fail("Device opened for a launch path rejected by the backend")

    result = run_case(write_case(tmp_path, case), tmp_path / "evidence", device_factory=factory)
    assert result["status"] == "ERROR"


def test_cli_command_is_blocked_after_incomplete_rpc_transition(tmp_path, monkeypatch):
    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    lease = ScriptedCliLease(None, {b"start_rpc_session\r": b"partial transition"})
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)

    with device.Device(None, tmp_path, timeout=0.025) as unit:
        with pytest.raises(HarnessError) as transition:
            unit.screenshot(tmp_path / "screen.png")
        assert transition.value.code == "timeout"
        with pytest.raises(HarnessError) as command:
            unit.command("help")
        assert command.value.code == "device_state"
    assert lease.writes == [b"start_rpc_session\r"]
    assert lease.closed
    assert not (tmp_path / "screen.png").exists()


def test_log_read_failure_still_attempts_ctrl_c(tmp_path, monkeypatch):
    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    class FailedLogRead(ScriptedCliLease):
        def read(self, size, deadline):
            if self.writes == [b"log debug\r"]:
                raise HarnessError("serial_read", "scripted read error")
            return super().read(size, deadline)

    lease = FailedLogRead(None, {b"log debug\r": b"", b"\x03": b"\r\n>: "})
    monkeypatch.setattr(device, "SerialLease", lambda _: lease)

    with pytest.raises(HarnessError) as failure:
        with device.Device(None, tmp_path, timeout=0.05) as unit:
            unit.capture_logs(0.015)
    assert failure.value.code == "serial_read"
    assert lease.writes == [b"log debug\r", b"\x03"]
    assert lease.closed


def test_failed_upload_ignores_only_abandoned_id_duplicates_for_cleanup():
    from flipper_hardware.errors import HarnessError
    from flipper_hardware.rpc import Rpc

    failed_id = None

    def respond(command_id, tag, payload):
        nonlocal failed_id
        if tag == 11:
            assert failed_id is None, "More chunks sent despite already readable error"
            failed_id = command_id
            return wire_packet(command_id, 4, status=7)
        assert tag == 19
        return wire_packet(failed_id, 4, status=7) + wire_packet(command_id, 4)

    class AvailableWire(FragmentingWire):
        def read_available(self, size):
            available = bytes(self.pending[:size])
            del self.pending[:size]
            return available

    transport = AvailableWire(respond)
    rpc = Rpc(transport, 0.1)
    with pytest.raises(HarnessError) as failed:
        rpc.upload("/ext/apps/Tools/hw_verify_counter.fap", bytes(1024))
    assert failed.value.code == "rpc_status"
    assert failed.value.details["rpc_status"] == 7
    assert [tag for _, tag, _ in transport.requests] == [11]
    stop = rpc.request(19)
    assert stop.command_id != failed_id and stop.status == 0


def test_wrong_post_launch_app_is_not_claimed_for_cleanup(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from flipper_hardware import device
    from flipper_hardware.errors import HarnessError

    unit = device.Device(None, tmp_path)
    commands = []
    rpc_requests = []
    states = iter([None, "Storage"])

    def command(name):
        commands.append(name)
        return {"parsed": {"application": next(states)}}

    def request(tag, payload):
        rpc_requests.append(tag)
        return SimpleNamespace(command_id=1, status=0)

    remote = "/ext/apps/Tools/hw_verify_counter.fap"
    monkeypatch.setattr(unit, "command", command)
    monkeypatch.setattr(unit, "_check_target", lambda: None)
    monkeypatch.setattr(unit, "_enter_rpc", lambda: SimpleNamespace(request=request))
    monkeypatch.setattr(unit, "_remote_md5", lambda *_: "a" * 32)
    unit._installed[remote] = {"remote_md5": "a" * 32, "application": "HW Verify Counter"}

    with pytest.raises(HarnessError) as failure:
        unit.launch(remote)
    assert failure.value.code == "app_ownership"
    assert unit.close_app()["closed"] is False
    assert commands == ["loader info", "loader info"]
    assert rpc_requests == [16]
