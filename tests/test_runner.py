import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from PIL import Image, ImageDraw

from flipper_hardware.runner import finish_evidence, prepare_evidence, run_case


class FakeDevice:
    cleanup_errors = ()
    session_events = ({"mode": "cli"},)
    claims = 0

    def __init__(self, port, evidence_dir, timeout):
        self.evidence_dir = evidence_dir

    def __enter__(self):
        type(self).claims += 1
        return self

    def __exit__(self, *exc):
        type(self).claims -= 1

    def probe(self):
        return {"status": "ok", "identity": {"serial": "offline-fixture"}}

    def command(self, name):
        (self.evidence_dir / "command.txt").write_text("free: 1024")
        return {"status": "ok", "output": "free: 1024"}

    def screenshot(self, path):
        image = Image.new("1", (128, 64), 1)
        draw = ImageDraw.Draw(image)
        for i in range(8):
            x = 4 + 15 * i
            draw.rectangle((x, 35, x + 9, 44), fill=0 if i < 2 else 1, outline=0)
        image.save(path)
        return {"status": "ok"}


def _case(tmp_path, steps, assertions):
    path = tmp_path / "case.json"
    path.write_text(json.dumps({"version": 1, "name": "offline fixture", "steps": steps, "assertions": assertions}))
    return path


@pytest.mark.parametrize("expected,status", [("1024", "PASS"), ("2048", "FAIL")])
def test_command_assertion_and_provenance(tmp_path, expected, status):
    step = {"id": "mem", "action": "command", "args": {"name": "free"}}
    assertion = {"step": "mem", "check": "output_contains", "expected": expected}
    source = _case(tmp_path, [step], [assertion])
    evidence = tmp_path / "evidence"
    report = run_case(source, evidence, device_factory=FakeDevice)
    assert report["status"] == status
    assert report["assertions"][0]["status"] == status
    assert report["device"]["serial"] == "offline-fixture"
    assert report["case"]["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert report["steps"][0]["artifacts"][0]["sha256"] == hashlib.sha256(b"free: 1024").hexdigest()
    assert report["connection"]["after"] == "released"
    assert FakeDevice.claims == 0


def test_counter_uses_png_pixels(tmp_path):
    step = {"id": "screen", "action": "screenshot", "args": {}}
    assertion = {"step": "screen", "check": "counter_count", "expected": 2}
    source = _case(tmp_path, [step], [assertion])
    report = run_case(source, tmp_path / "evidence", device_factory=FakeDevice)
    assert report["status"] == "PASS"
    assert report["steps"][0]["artifacts"][0]["path"] == "screen.png"


def test_invalid_later_step_prevents_device_factory(tmp_path):
    steps = [
        {"id": "first", "action": "probe", "args": {}},
        {"id": "bad", "action": "launch", "args": {"remote": "/ext/apps/Tools/hw_verify_a.fap\nhelp"}},
    ]
    source = _case(tmp_path, steps, [])
    report = run_case(source, tmp_path / "evidence", device_factory=lambda *a, **kw: pytest.fail("device opened"))
    assert report["status"] == "ERROR"
    assert "project-owned" in report["error"]["message"]


def test_invalid_fap_manifest_prevents_device_factory(tmp_path):
    (tmp_path / "invalid.fap").write_bytes(b"\x7fELF" + bytes(52))
    steps = [
        {"id": "first", "action": "probe", "args": {}},
        {
            "id": "install",
            "action": "install",
            "args": {"local": "invalid.fap", "remote": "/ext/apps/Tools/hw_verify_counter.fap"},
        },
    ]
    report = run_case(
        _case(tmp_path, steps, []),
        tmp_path / "evidence",
        device_factory=lambda *a, **kw: pytest.fail("device opened with an invalid FAP"),
    )
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == "invalid_fap"
    assert report["steps"] == []


def test_evidence_directory_reservation_prevents_concurrent_writers(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    ready = Barrier(2)

    def reserve():
        ready.wait(timeout=5)
        try:
            return prepare_evidence(evidence)
        except ValueError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(reserve)
        second = pool.submit(reserve)
        results = [first.result(timeout=5), second.result(timeout=5)]
    assert results.count(evidence) == 1
    assert any("already reserved" in str(result) for result in results)
    finish_evidence(evidence / "report.json", {"status": "OK"})
    assert sorted(path.name for path in evidence.iterdir()) == ["report.json"]
    with pytest.raises(ValueError, match="must be empty"):
        prepare_evidence(evidence)
    assert json.loads((evidence / "report.json").read_text()) == {"status": "OK"}


def test_no_assertions_yields_observation(tmp_path):
    step = {"id": "mem", "action": "command", "args": {"name": "free"}}
    report = run_case(_case(tmp_path, [step], []), tmp_path / "evidence", device_factory=FakeDevice)
    assert (report["status"], report["verdict"]) == ("OBSERVATION", "not_run")


def test_non_ok_action_cannot_pass_assertions(tmp_path):
    class FailedDevice(FakeDevice):
        def command(self, name):
            return {"status": "error", "output": "would match"}

    step = {"id": "mem", "action": "command", "args": {"name": "free"}}
    assertion = {"step": "mem", "check": "output_contains", "expected": "match"}
    report = run_case(_case(tmp_path, [step], [assertion]), tmp_path / "evidence", device_factory=FailedDevice)
    assert report["status"] == "ERROR"
    assert report["steps"][0]["status"] == "ERROR"
    assert report["assertions"] == []
    assert FailedDevice.claims == 0


def test_counter_case_exercises_ordered_device_lifecycle(tmp_path, monkeypatch):
    from flipper_hardware import runner

    class CounterDevice(FakeDevice):
        running = False
        count = 0

        def launch(self, remote_path):
            assert not self.running
            assert remote_path == "/ext/apps/Tools/hw_verify_counter.fap"
            self.running, self.count = True, 0
            return {"status": "ok"}

        def press(self, key, kind):
            assert self.running
            assert kind == "short"
            if key == "ok":
                self.count = min(self.count + 1, 8)
            elif key == "back":
                self.running = False
            return {"status": "ok"}

        def command(self, name):
            assert name == "loader_info"
            output = "Application is running" if self.running else "No application is running"
            return {"status": "ok", "output": output}

        def screenshot(self, path):
            assert self.running
            image = Image.new("1", (128, 64), 1)
            draw = ImageDraw.Draw(image)
            for i in range(8):
                x = 4 + 15 * i
                draw.rectangle((x, 35, x + 9, 44), fill=0 if i < self.count else 1, outline=0)
            image.save(path)
            return {"status": "ok"}

    monkeypatch.setattr(runner.time, "sleep", lambda seconds: None)
    example = Path(__file__).resolve().parents[1] / "examples" / "cases" / "counter.json"
    report = run_case(example, tmp_path / "evidence", device_factory=CounterDevice)
    assert report["status"] == "PASS"
    assert [check["expected"] for check in report["assertions"] if check["check"] == "counter_count"] == [
        0, 1, 2, 3, 4, 5, 5, 6, 7, 8, 8, 0,
    ]
