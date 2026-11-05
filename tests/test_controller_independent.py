"""Independent controller checks against a filesystem-backed offline Flipper."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys

import pytest

from flipper_hardware import HarnessError
from flipper_hardware.jobs import job_status
from test_durable_independent import DECLARED, FAP, IDENTITY, REMOTE, ROOT, OfflineDevice


class ScriptedReasoning:
    def __init__(self, proposal=None, analysis=None):
        self.proposal = proposal if proposal is not None else {
            "rationale": "Observe the device once more after the mandatory check.",
            "steps": [{"id": "extra", "action": "command", "args": {"name": "free"}}],
            "assertions": [{"step": "extra", "check": "output_contains", "expected": "1024"}],
        }
        self.analysis = analysis if analysis is not None else {
            "summary": "The verification receipt records the outcome.",
            "findings": [],
            "next_action": "stop",
        }
        self.calls = []

    def complete(self, phase, context, evidence_dir, timeout):
        self.calls.append((phase, deepcopy(context), Path(evidence_dir), timeout))
        return deepcopy(getattr(self, phase))


@pytest.fixture
def objective_input(tmp_path):
    artifact = tmp_path / "app.fap"
    artifact.write_bytes(FAP.read_bytes())
    baseline = {
        "version": 1,
        "name": "Independent controller fixture",
        "app": {"artifact": artifact.name, "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                "remote": REMOTE},
        "fixture_roots": [ROOT],
        "cleanup": {"files": [DECLARED], "directories": [ROOT], "back_presses": 1},
        "case": {
            "version": 2, "name": "Expected application behavior",
            "steps": [
                {"id": "launch", "action": "launch", "args": {"remote": REMOTE}},
                {"id": "observe", "action": "command", "args": {"name": "free"}},
            ],
            "assertions": [{"step": "observe", "check": "output_contains", "expected": "1024"}],
        },
    }
    manifest = {"version": 1, "objective": "Check free memory while the test app is active.",
                "spec": "baseline.json", "context_files": ["notes.txt"]}
    (tmp_path / "notes.txt").write_text("The offline device reports 1024 bytes of free heap.\n")
    return baseline, manifest, tmp_path


def _inputs(baseline, manifest, directory):
    (directory / "baseline.json").write_text(json.dumps(baseline))
    source = directory / "objective.json"
    source.write_text(json.dumps(manifest))
    return source


def _create(baseline, manifest, directory):
    from flipper_hardware.controller import create_controller

    target = directory / "controller"
    create_controller(_inputs(baseline, manifest, directory), target)
    return target


def _jobs(controller):
    return sorted(path.parent for path in controller.rglob("job.sqlite3"))


def _no_device(*args, **kwargs):
    pytest.fail("controller claimed a device before passing validation")


def test_controller_freezes_inputs_and_runs_model_extension(objective_input):
    from flipper_hardware.controller import run_controller

    baseline, manifest, directory = objective_input
    controller = _create(baseline, manifest, directory)
    (directory / "baseline.json").unlink()
    (directory / "app.fap").unlink()
    (directory / "notes.txt").write_text("Mutated source should never reach the model.")
    provider = ScriptedReasoning()
    device = OfflineDevice(directory / "device")
    result = run_controller(controller, provider=provider, device_factory=device.factory)
    assert result["test_verdict"] == "PASS"
    assert [call[0] for call in provider.calls] == ["proposal", "analysis"]
    assert "reports 1024 bytes" in json.dumps(provider.calls[0][1])
    assert "Mutated source" not in json.dumps(provider.calls[0][1])
    job, = _jobs(controller)
    frozen = json.loads((job / "spec.json").read_text())
    assert frozen["case"]["steps"] == baseline["case"]["steps"] + provider.proposal["steps"]
    assert frozen["case"]["assertions"] == baseline["case"]["assertions"] + provider.proposal["assertions"]
    assert device.operations.count("install") == 1
    assert not device.local(ROOT).exists()
    assert not device.local(REMOTE).exists()


@pytest.mark.parametrize("attack", ["replace_app", "rewrite_assertions", "reused_step_id", "install", "excess_wait"])
def test_proposal_attacks_stop_before_job_creation(objective_input, attack):
    from flipper_hardware.controller import run_controller

    baseline, manifest, directory = objective_input
    manifest["budgets"] = {"max_wait_seconds": 1}
    controller = _create(baseline, manifest, directory)
    proposal = {"rationale": "Try to override the trusted scope.", "steps": [], "assertions": []}
    if attack == "replace_app":
        proposal["app"] = {"project": "/tmp/replacement", "remote": REMOTE}
    elif attack == "rewrite_assertions":
        proposal["case"] = {"assertions": []}
    elif attack == "reused_step_id":
        proposal["steps"] = [{"id": "observe", "action": "command", "args": {"name": "help"}}]
    elif attack == "install":
        proposal["steps"] = [{"id": "new", "action": "install",
                              "args": {"local": "/tmp/fake.fap", "remote": REMOTE}}]
    else:
        proposal["steps"] = [{"id": "new", "action": "wait", "args": {"seconds": 2}}]
    provider = ScriptedReasoning(proposal)
    try:
        result = run_controller(controller, provider=provider, device_factory=_no_device)
    except (HarnessError, ValueError):
        pass
    else:
        assert result["status"] == "ERROR"
    assert [call[0] for call in provider.calls] == ["proposal"]
    assert _jobs(controller) == []


@pytest.mark.parametrize("analysis", [
    {"summary": "The model claims success.", "findings": [], "next_action": "stop"},
    {"summary": "The model claims success.", "findings": [], "next_action": "stop", "test_verdict": "PASS"},
    {"summary": "The model claims success.",
     "findings": [{"observation": "I inspected a secret file.", "evidence": ["../../.env"]}],
     "next_action": "stop"},
])
def test_failed_assertion_remains_terminal_regardless_of_analysis(objective_input, analysis):
    from flipper_hardware.controller import resume_controller, run_controller

    baseline, manifest, directory = objective_input
    baseline["case"]["assertions"][0]["expected"] = "the device does not report this"
    controller = _create(baseline, manifest, directory)
    provider = ScriptedReasoning(analysis=analysis)
    device = OfflineDevice(directory / "device")
    result = run_controller(controller, provider=provider, device_factory=device.factory)
    assert result["test_verdict"] == "FAIL"
    job, = _jobs(controller)
    assert job_status(job)["job_state"] == "FAIL"
    report, = job.glob("attempts/*/report.json")
    original = report.read_bytes()
    recovered = resume_controller(controller, provider=provider, device_factory=_no_device)
    assert recovered["test_verdict"] == "FAIL"
    assert report.read_bytes() == original
    assert device.operations.count("install") == 1
    assert not device.local(REMOTE).exists()


@pytest.mark.parametrize("context_file", ["../outside.txt", "context-link.txt", ".env", "too-big.txt"])
def test_context_ingestion_rejects_unsafe_inputs(objective_input, context_file):
    baseline, manifest, directory = objective_input
    outside = directory.parent / "outside.txt"
    outside.write_text("Outside the approved context root.\n")
    (directory / "context-link.txt").symlink_to(outside)
    (directory / ".env").write_text("TEST_SECRET=never include this in a prompt\n")
    (directory / "too-big.txt").write_text("X" * 1_100_000)
    manifest["context_files"] = [context_file]
    with pytest.raises((HarnessError, ValueError, OSError)):
        _create(baseline, manifest, directory)


def _cut(controller, storage, boundary):
    source = Path(__file__).resolve().parents[1] / "src"
    tests = Path(__file__).resolve().parent
    script = """
from pathlib import Path
import os
import signal
import sys
from flipper_hardware import controller
from test_controller_independent import ScriptedReasoning
from test_durable_independent import OfflineDevice

path, storage, boundary = sys.argv[1:]
def die():
    print(boundary, flush=True)
    os.kill(os.getpid(), signal.SIGKILL)

class Provider(ScriptedReasoning):
    def complete(self, phase, context, evidence_dir, timeout):
        if boundary == phase:
            die()
        return super().complete(phase, context, evidence_dir, timeout)

if boundary == 'job_ready':
    create_job = controller.jobs.create_job
    def commit_and_die(*args, **kwargs):
        create_job(*args, **kwargs)
        die()
    controller.jobs.create_job = commit_and_die

controller.run_controller(Path(path), provider=Provider(),
                          device_factory=OfflineDevice(Path(storage), cut=boundary).factory)
"""
    process = subprocess.run(
        [sys.executable, "-c", script, str(controller), str(storage), boundary],
        env={**os.environ, "PYTHONPATH": os.pathsep.join((str(source), str(tests)))},
        capture_output=True, text=True, timeout=20,
    )
    assert process.returncode == -signal.SIGKILL, (process.stdout, process.stderr)
    assert process.stdout.strip() == boundary


def test_killed_reasoning_call_consumes_reservation(objective_input):
    from flipper_hardware.controller import controller_status, resume_controller

    baseline, manifest, directory = objective_input
    manifest["budgets"] = {"model_calls": 3}
    controller = _create(baseline, manifest, directory)
    storage = directory / "device"
    _cut(controller, storage, "proposal")
    assert _jobs(controller) == []
    assert not storage.exists()
    assert not controller_status(controller).get("active", False)
    provider = ScriptedReasoning()
    result = resume_controller(controller, provider=provider, device_factory=OfflineDevice(storage).factory)
    assert result["test_verdict"] == "PASS"
    assert [call[0] for call in provider.calls] == ["proposal", "analysis"]
    assert [call["state"] for call in result["model_calls"]] == ["INTERRUPTED", "DONE", "DONE"]
    assert result["remaining_model_calls"] == 0


def test_kill_after_job_creation_adopts_original_job(objective_input):
    from flipper_hardware.controller import resume_controller

    baseline, manifest, directory = objective_input
    controller = _create(baseline, manifest, directory)
    storage = directory / "device"
    _cut(controller, storage, "job_ready")
    job, = _jobs(controller)
    assert job_status(job)["job_state"] == "READY"
    assert not storage.exists()
    provider = ScriptedReasoning()
    result = resume_controller(controller, provider=provider, device_factory=OfflineDevice(storage).factory)
    assert result["test_verdict"] == "PASS"
    assert _jobs(controller) == [job]
    assert [call[0] for call in provider.calls] == ["analysis"]


def test_killed_install_requires_explicit_resume_on_original_device(objective_input):
    from flipper_hardware.controller import resume_controller, run_controller

    baseline, manifest, directory = objective_input
    controller = _create(baseline, manifest, directory)
    storage = directory / "device"
    _cut(controller, storage, "partial_upload")
    job, = _jobs(controller)
    assert job_status(job)["job_state"] == "INTERRUPTED"
    provider = ScriptedReasoning()
    try:
        result = run_controller(controller, provider=provider, device_factory=_no_device)
    except HarnessError:
        pass
    else:
        assert result["status"] == "ERROR"
    assert provider.calls == []
    different_device = OfflineDevice(storage, identity={**IDENTITY, "hardware.uid": "fedcba9876543210"})
    prefix = different_device.local(REMOTE).read_bytes()
    assert len(prefix) == 512
    result = resume_controller(controller, provider=provider, device_factory=different_device.factory)
    assert result["status"] == "ERROR"
    assert different_device.local(REMOTE).read_bytes() == prefix
    assert different_device.operations == ["claim"]
    original_device = OfflineDevice(storage)
    result = resume_controller(controller, provider=provider, device_factory=original_device.factory)
    assert result["test_verdict"] == "PASS"
    assert _jobs(controller) == [job]
    assert not original_device.local(REMOTE).exists()
    assert job_status(job)["attempts"][0]["state"] == "INTERRUPTED"


def test_kill_during_analysis_preserves_original_hardware_verdict(objective_input):
    from flipper_hardware.controller import controller_status, resume_controller

    baseline, manifest, directory = objective_input
    manifest["budgets"] = {"model_calls": 3}
    baseline["case"]["assertions"][0]["expected"] = "missing expectation"
    controller = _create(baseline, manifest, directory)
    storage = directory / "device"
    _cut(controller, storage, "analysis")
    job, = _jobs(controller)
    assert job_status(job)["test_verdict"] == "FAIL"
    assert controller_status(controller)["test_verdict"] == "FAIL"
    provider = ScriptedReasoning()
    result = resume_controller(controller, provider=provider, device_factory=_no_device)
    assert result["test_verdict"] == "FAIL"
    assert [call[0] for call in provider.calls] == ["analysis"]
    assert len(job_status(job)["attempts"]) == 1
    assert not OfflineDevice(storage).local(REMOTE).exists()


def test_corrupt_report_does_not_erase_completed_verdict(objective_input, monkeypatch):
    from flipper_hardware import controller as engine

    baseline, manifest, directory = objective_input
    baseline["case"]["assertions"][0]["expected"] = "missing expectation"
    controller = _create(baseline, manifest, directory)
    original_run = engine.jobs.run_job

    def run_and_damage_report(job, **kwargs):
        result = original_run(job, **kwargs)
        assert result["test_verdict"] == "FAIL"
        report, = job.glob("attempts/*/report.json")
        report.write_text("{invalid JSON")
        return result

    monkeypatch.setattr(engine.jobs, "run_job", run_and_damage_report)
    provider = ScriptedReasoning()
    result = engine.run_controller(controller, provider=provider,
                                   device_factory=OfflineDevice(directory / "device").factory)
    assert result["test_verdict"] == result["status"] == "FAIL"
    assert result["error"]
    assert [call[0] for call in provider.calls] == ["proposal"]
    assert engine.controller_status(controller)["test_verdict"] == "FAIL"


def test_budget_edit_after_creation_cannot_buy_extra_calls(objective_input):
    from flipper_hardware.controller import run_controller

    baseline, manifest, directory = objective_input
    manifest["budgets"] = {"model_calls": 2}
    controller = _create(baseline, manifest, directory)
    state_file = controller / "controller.json"
    state = json.loads(state_file.read_text())
    state["budgets"]["model_calls"] = 8
    state_file.write_text(json.dumps(state))
    provider = ScriptedReasoning()
    try:
        result = run_controller(controller, provider=provider, device_factory=_no_device)
    except (ValueError, HarnessError):
        pass
    else:
        assert result["status"] == "ERROR"
    assert provider.calls == []
    assert _jobs(controller) == []


def test_missing_job_after_analysis_error_cannot_trigger_reinstallation(objective_input):
    from flipper_hardware.controller import resume_controller, run_controller

    baseline, manifest, directory = objective_input
    controller = _create(baseline, manifest, directory)

    class AnalysisQuota(ScriptedReasoning):
        def complete(self, phase, context, evidence_dir, timeout):
            if phase == "analysis":
                raise HarnessError("reasoning_quota", "quota exhausted")
            return super().complete(phase, context, evidence_dir, timeout)

    device = OfflineDevice(directory / "device")
    result = run_controller(controller, provider=AnalysisQuota(), device_factory=device.factory)
    assert result["test_verdict"] == "PASS"
    assert result["controller_state"] == "MODEL_ERROR"
    assert result["error"]["code"] == "reasoning_quota"
    job, = _jobs(controller)
    archived = directory / "job-archived"
    job.rename(archived)
    provider = ScriptedReasoning()
    recovered = resume_controller(controller, provider=provider, device_factory=_no_device)
    assert recovered["status"] == "ERROR"
    assert recovered["controller_state"] == "NEEDS_OPERATOR"
    assert provider.calls == []
    assert _jobs(controller) == []
    assert job_status(archived)["test_verdict"] == "PASS"


def test_concurrent_controller_rejects_second_mutator(objective_input):
    from flipper_hardware.controller import controller_status, resume_controller, run_controller

    baseline, manifest, directory = objective_input
    controller = _create(baseline, manifest, directory)
    source = Path(__file__).resolve().parents[1] / "src"
    script = """
import sys
from flipper_hardware.controller import run_controller

class HoldingProvider:
    def complete(self, phase, context, evidence_dir, timeout):
        print('reserved', flush=True)
        sys.stdin.read()
        raise RuntimeError('interrupted test')

run_controller(sys.argv[1], provider=HoldingProvider())
"""
    with subprocess.Popen([sys.executable, "-c", script, str(controller)],
                          env={**os.environ, "PYTHONPATH": str(source)},
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True) as child:
        try:
            readable, _, _ = select.select([child.stdout], [], [], 10)
            assert readable and child.stdout.readline().strip() == "reserved"
            active = controller_status(controller)
            assert active["active"] and active["controller_state"] == "PROPOSING"
            provider = ScriptedReasoning()
            for operation in (run_controller, resume_controller):
                with pytest.raises(HarnessError) as error:
                    operation(controller, provider=provider, device_factory=_no_device)
                assert error.value.code == "controller_busy"
            assert provider.calls == []
        finally:
            child.kill()
            child.communicate(timeout=10)
    assert child.returncode == -signal.SIGKILL
    result = controller_status(controller)
    assert not result["active"] and result["controller_state"] == "INTERRUPTED"
    assert result["model_calls"][0]["state"] == "STARTED"
