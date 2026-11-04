import json
import os
import select
import signal
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from flipper_hardware.cli import main
from flipper_hardware.device import FIRMWARE_COMMIT
from flipper_hardware.errors import HarnessError
from flipper_hardware.jobs import create_job, job_status, recover_job, resume_job, run_job
from test_verification import FAP, REMOTE, FakeDevice, ok, sha, spec


def _create(tmp_path, spec, **kwargs):
    source = tmp_path / "source.json"
    source.write_text(json.dumps(spec))
    job = tmp_path / "job"
    result = create_job(source, job, **kwargs)
    assert result["job_state"] == "READY"
    return source, job, result


class PinnedDevice(FakeDevice):
    uid = "0011223344556677"

    def probe(self):
        return ok(identity={
            "hardware.uid": self.uid,
            "firmware.origin.fork": "Official",
            "firmware.version": "1.5.1",
            "firmware.commit.dirty": "false",
            "firmware.commit.hash": FIRMWARE_COMMIT,
            "firmware.api.major": "88",
            "firmware.api.minor": "2",
            "protobuf.version.major": "0",
            "protobuf.version.minor": "25",
        })


def _no_device(*args, **kwargs):
    pytest.fail("unexpected device access")


def test_create_validates_before_reserving_directory(tmp_path, spec):
    spec["cleanup"]["back_presses"] = -1
    source = tmp_path / "source.json"
    source.write_text(json.dumps(spec))
    directory = tmp_path / "job"
    with pytest.raises(ValueError, match="back_presses"):
        create_job(source, directory)
    assert not directory.exists()


def test_source_job_builds_once_and_runs_from_frozen_bytes(tmp_path, spec):
    project = tmp_path / "project"
    project.mkdir()
    (project / "application.fam").write_text("App()")
    spec["app"] = {"project": "project", "remote": spec["app"]["remote"]}
    build_calls = []

    def build(local, ufbt, sdk_dir, evidence_dir, *, timeout):
        assert (local, ufbt, sdk_dir, timeout) == (project, "ufbt", "sdk", 18)
        build_calls.append(local)
        evidence_dir.mkdir()
        (evidence_dir / "output.fap").write_bytes(FAP.read_bytes())
        return {"status": "BUILT", "fap": {"path": "output.fap", "sha256": sha(FAP.read_bytes())}}

    source, job, ready = _create(tmp_path, spec, ufbt="ufbt", sdk_dir="sdk", build_timeout=18, build_factory=build)
    assert ready["manifest"]["artifact"]["sha256"] == sha(FAP.read_bytes())
    assert json.loads((job / "spec.json").read_text())["app"]["artifact"] == "app.fap"
    assert not ((job / "app.fap").stat().st_mode & 0o222)
    source.unlink()
    (project / "application.fam").unlink()
    result = run_job(job, device_factory=PinnedDevice().factory)
    assert result["status"] == "FAIL"
    assert build_calls == [project]
    evidence = job / result["attempts"][0]["evidence_dir"] / "report.json"
    before = evidence.read_bytes()
    assert run_job(job, device_factory=_no_device)["status"] == "FAIL"
    assert resume_job(job, device_factory=_no_device)["status"] == "FAIL"
    assert evidence.read_bytes() == before
    assert len(job_status(job)["attempts"]) == 1


@pytest.mark.parametrize("name", ["app.fap", "spec.json"])
def test_frozen_input_tamper_rejected_before_device(tmp_path, spec, name):
    _, job, _ = _create(tmp_path, spec)
    frozen = job / name
    frozen.chmod(0o644)
    frozen.write_bytes(frozen.read_bytes() + b" ")
    with pytest.raises(HarnessError, match="manifest"):
        run_job(job, device_factory=_no_device)
    assert job_status(job)["attempts"] == []


def test_empty_assertions_terminal_observation_has_cli_exit_3(tmp_path, spec, capsys):
    spec["case"]["assertions"] = []
    _, job, _ = _create(tmp_path, spec)
    result = run_job(job, device_factory=PinnedDevice().factory)
    assert result["job_state"] == result["test_verdict"] == "OBSERVATION"
    assert main(["job-resume", str(job)]) == 3
    assert json.loads(capsys.readouterr().out)["job_state"] == "OBSERVATION"


def test_killed_attempt_before_first_checkpoint_is_recoverable_offline(tmp_path, spec):
    _, job, _ = _create(tmp_path, spec, max_attempts=1, max_recoveries=1)
    script = """
import sys
from flipper_hardware.job_store import JobStore

store = JobStore(sys.argv[1])
with store.lease(exclusive=True):
    store.reserve("attempt", 1, 1)
    print("reserved", flush=True)
    input()
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    with subprocess.Popen([sys.executable, "-c", script, str(job)], env=env, text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            ready, _, _ = select.select([child.stdout], [], [], 5)
            assert ready and child.stdout.readline().strip() == "reserved"
            active = job_status(job)
            assert active["active"] and active["job_state"] == "RUNNING"
            with pytest.raises(HarnessError) as failure:
                recover_job(job, device_factory=_no_device)
            assert failure.value.code == "job_busy"
        finally:
            child.kill()
            child.wait(timeout=5)
    stale = job_status(job)
    assert stale["job_state"] == "INTERRUPTED"
    assert stale["persisted_state"] == "RUNNING"
    assert stale["remaining_attempts"] == 0
    blocked = run_job(job, device_factory=_no_device)
    assert blocked["error"]["code"] == "job_recovery_required"
    recovered = recover_job(job, device_factory=_no_device)
    assert recovered["job_state"] == "RECOVERED"
    assert recovered["attempts"][0]["state"] == "INTERRUPTED"
    assert recovered["test_verdict"] == "NOT_RUN"
    assert recover_job(job, device_factory=_no_device)["recoveries"] == recovered["recoveries"]
    exhausted = resume_job(job, device_factory=_no_device)
    assert exhausted["error"]["code"] == "attempt_budget_exhausted"


def test_recovery_budget_exhaustion_preserves_original_failed_verdict(tmp_path, spec):
    _, job, _ = _create(tmp_path, spec, max_recoveries=1)
    result = run_job(job, device_factory=PinnedDevice(stuck=True).factory)
    assert result["job_state"] == "ERROR"
    assert result["test_verdict"] == "FAIL"
    report = job / "attempts" / "0001" / "report.json"
    original = report.read_bytes()
    wrong_device = PinnedDevice()
    wrong_device.uid = "ffeeddccbbaa9988"
    recovered = recover_job(job, device_factory=wrong_device.factory)
    assert recovered["job_state"] == "NEEDS_OPERATOR"
    assert wrong_device.calls == ["claim", "release"]
    assert recovered["test_verdict"] == "FAIL"
    blocked = resume_job(job, device_factory=_no_device)
    assert blocked["error"]["code"] == "recovery_budget_exhausted"
    assert report.read_bytes() == original
    with sqlite3.connect(job / "job.sqlite3") as conn:
        reservations = conn.execute("SELECT event FROM events WHERE event LIKE '%_reserved' ORDER BY id").fetchall()
    assert reservations == [("attempt_reserved",), ("recovery_reserved",)]


def test_fresh_attempt_refuses_different_device_even_after_offline_recovery(tmp_path, spec):
    _, job, _ = _create(tmp_path, spec)
    first = PinnedDevice()
    first.remote[REMOTE] = b"preexisting"
    assert run_job(job, device_factory=first.factory)["job_state"] == "ERROR"
    assert job_status(job)["device_uid"] == first.uid
    assert first.calls == ["claim", "release"]

    second = PinnedDevice()
    second.uid = "ffeeddccbbaa9988"
    result = resume_job(job, device_factory=second.factory)
    assert result["job_state"] == "ERROR"
    assert result["device_uid"] == first.uid
    assert result["attempts"][-1]["error"]["details"]["cause"]["code"] == "job_device_mismatch"
    assert second.calls == ["claim", "release"]
    assert recover_job(job, device_factory=_no_device)["job_state"] == "RECOVERED"


def test_job_creation_interruption_leaves_no_ready_journal(tmp_path, spec):
    project = tmp_path / "project"
    project.mkdir()
    (project / "application.fam").write_text("App()")
    spec["app"] = {"project": "project", "remote": REMOTE}
    source = tmp_path / "source.json"
    source.write_text(json.dumps(spec))
    job = tmp_path / "job"
    script = """
import os
import signal
import sys
from flipper_hardware.jobs import create_job

def interrupt(*args, **kwargs):
    os.kill(os.getpid(), signal.SIGKILL)

create_job(*sys.argv[1:], ufbt="fake", sdk_dir="fake", build_factory=interrupt)
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    result = subprocess.run([sys.executable, "-c", script, str(source), str(job)], env=env, timeout=5)
    assert result.returncode == -signal.SIGKILL
    assert job.exists()
    with pytest.raises(HarnessError) as failure:
        run_job(job, device_factory=_no_device)
    assert failure.value.code == "job_not_ready"


def test_clean_recovery_of_failed_case_keeps_terminal_failure(tmp_path, spec):
    _, job, _ = _create(tmp_path, spec)
    device = PinnedDevice(stuck=True)
    failed = run_job(job, device_factory=device.factory)
    assert failed["job_state"] == "ERROR"
    assert failed["test_verdict"] == "FAIL"
    attempt_receipt = job / "attempts" / "0001" / "report.json"
    original = attempt_receipt.read_bytes()

    # An operator independently returned the known app to idle.
    device.app = None
    result = resume_job(job, device_factory=device.factory)
    assert result["job_state"] == result["test_verdict"] == "FAIL"
    assert result["recoveries"][0]["state"] == "CLEAN"
    assert len(result["attempts"]) == 1
    assert attempt_receipt.read_bytes() == original
    assert device.remote == {}
