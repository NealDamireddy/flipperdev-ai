"""Independent crash and recovery checks using an offline storage/loader model."""

import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import sqlite3
import subprocess
import sys
from contextlib import closing
from types import SimpleNamespace

import pytest

from flipper_hardware import HarnessError
from flipper_hardware.device import FIRMWARE_COMMIT

REMOTE = "/ext/apps/Tools/hw_verify_durable_review.fap"
ROOT = "/ext/apps_data/hw_verify_durable_review"
DECLARED = ROOT + "/settings.bin"
UNKNOWN = ROOT + "/unknown.bin"
NAME = "HW Verify Counter"
FAP = Path(__file__).resolve().parents[1] / "evidence/live_wrapper_build_v1/hw_verify_counter.fap"
IDENTITY = {
    "hardware.uid": "0011223344556677",
    "firmware.origin.fork": "Official",
    "firmware.version": "1.5.1",
    "firmware.commit.dirty": "false",
    "firmware.commit.hash": FIRMWARE_COMMIT,
    "firmware.api.major": "88",
    "firmware.api.minor": "2",
    "protobuf.version.major": "0",
    "protobuf.version.minor": "25",
}


class OfflineDevice:
    """Filesystem-backed state survives a child process's forced exit."""

    def __init__(self, storage, cut=None, identity=None):
        self.storage = storage
        self.cut = cut
        self.identity = identity or IDENTITY
        self.operations = []
        self.session_events = []
        self.cleanup_errors = []

    def factory(self, port, directory, *, timeout, fixture_roots):
        assert list(fixture_roots) == [ROOT]
        self.directory = directory
        self.operations.append("claim")
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.session_events.append({"event": "released"})

    def local(self, path):
        return self.storage / path.removeprefix("/ext/")

    @property
    def loader(self):
        return self.storage / "loader"

    def kill(self, boundary):
        if self.cut == boundary:
            print(boundary, flush=True)
            os.kill(os.getpid(), signal.SIGKILL)

    def probe(self):
        self.kill("preinstall_probe")
        return {"status": "ok", "identity": dict(self.identity)}

    def command(self, name):
        if name == "loader info":
            if "free" in self.operations:
                self.kill("teardown_first_read")
            app = self.loader.read_text() if self.loader.exists() else None
            return {"status": "ok", "parsed": {"application": app}}
        assert name == "free"
        self.operations.append("free")
        return {"status": "ok", "output": "free heap: 1024"}

    def _enter_rpc(self):
        return self

    def storage_stat(self, path):
        local = self.local(path)
        self.last_reply = SimpleNamespace(command_id=42, status=0 if local.exists() else 7)
        if local.is_file():
            return "file", local.stat().st_size
        if local.is_dir():
            return "directory", 0
        return None

    def download(self, path, limit):
        data = self.local(path).read_bytes()
        assert len(data) <= limit
        return data

    def install(self, staged, remote):
        assert remote == REMOTE and not self.loader.exists()
        assert self.storage_stat(remote) is None
        self.operations.append("install")
        data = Path(staged).read_bytes()
        target = self.local(remote)
        target.parent.mkdir(parents=True, exist_ok=True)
        if self.cut == "hold_install":
            print("hold_install", flush=True)
            sys.stdin.read()
        if self.cut == "partial_upload":
            target.write_bytes(data[:512])
            self.kill("partial_upload")
        target.write_bytes(data)
        return {"status": "ok", "verified": True, "remote_path": remote, "application": NAME,
                "sha256": hashlib.sha256(data).hexdigest(),
                "remote_md5": hashlib.md5(data, usedforsecurity=False).hexdigest()}

    def launch(self, remote):
        assert remote == REMOTE and self.local(remote).is_file()
        assert not self.loader.exists()
        self.operations.append("launch")
        self.loader.write_text(NAME)
        self.local(ROOT).mkdir(parents=True)
        self.local(DECLARED).write_bytes(b"saved")
        self.kill("app_started")
        return {"status": "ok", "remote_path": remote, "application": NAME,
                "installed_this_session": True,
                "remote_md5": hashlib.md5(self.local(remote).read_bytes(), usedforsecurity=False).hexdigest()}

    def press(self, key, kind="short"):
        assert key == "back"
        self.operations.append("back")
        self.kill("back_dispatched")
        self.loader.unlink()
        return {"status": "ok"}

    def read_fixture(self, path):
        assert path == DECLARED
        data = self.local(path).read_bytes()
        return {"status": "ok", "remote_path": path, "sha256": hashlib.sha256(data).hexdigest()}

    def remove_fixture_file(self, path, sha):
        assert path == DECLARED and not self.loader.exists()
        assert self.read_fixture(path)["sha256"] == sha
        self.operations.append("remove_file")
        self.local(path).unlink()
        return {"status": "ok", "verified": True}

    def remove_fixture_directory(self, path):
        assert path == ROOT and not self.loader.exists()
        self.operations.append("remove_directory")
        if self.local(path).exists():
            try:
                self.local(path).rmdir()
            except OSError as exc:
                raise HarnessError("fixture_directory_not_empty", "Unknown entries remain") from exc
        return {"status": "ok", "verified_absent": True}

    def uninstall(self, path, sha):
        assert path == REMOTE and not self.loader.exists()
        self.operations.append("uninstall")
        if self.local(path).exists():
            assert hashlib.sha256(self.local(path).read_bytes()).hexdigest() == sha
            self.local(path).unlink()
            self.kill("uninstall_dispatched")
        return {"status": "ok", "verified_absent": True}

    def list_fixture(self, path):
        assert path == ROOT
        entries = self.storage_list(path, 128)
        return {"status": "ok", "remote_path": path, "entries": entries}

    def storage_list(self, path, limit):
        entries = [{"name": item.name, "type": "directory" if item.is_dir() else "file",
                    "size": 0 if item.is_dir() else item.stat().st_size}
                   for item in self.local(path).iterdir()]
        assert len(entries) <= limit
        return entries


@pytest.fixture
def job_input(tmp_path):
    artifact = tmp_path / "original.fap"
    artifact.write_bytes(FAP.read_bytes())
    spec = tmp_path / "original.json"
    spec.write_text(json.dumps({
        "version": 1, "name": "durable independent fixture",
        "app": {"artifact": artifact.name, "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
                "remote": REMOTE},
        "fixture_roots": [ROOT],
        "cleanup": {"files": [DECLARED], "directories": [ROOT], "back_presses": 1},
        "case": {
            "version": 1, "name": "owned app and observed free memory",
            "steps": [
                {"id": "launch", "action": "launch", "args": {"remote": REMOTE}},
                {"id": "observe", "action": "command", "args": {"name": "free"}},
            ],
            "assertions": [{"step": "observe", "check": "output_contains", "expected": "1024"}],
        },
    }))
    return spec, artifact, tmp_path / "job", tmp_path / "device"


def _child(job, storage, cut, *, operation="run"):
    source = Path(__file__).resolve().parents[1] / "src"
    return subprocess.Popen(
        [sys.executable, "-c", """
from pathlib import Path
import sys
from flipper_hardware.jobs import recover_job, run_job
from test_durable_independent import OfflineDevice

job, storage, cut, operation = sys.argv[1:]
execute = {"run": run_job, "recover": recover_job}[operation]
execute(Path(job), device_factory=OfflineDevice(Path(storage), cut).factory)
""", str(job), str(storage), cut, operation],
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(source), str(Path(__file__).resolve().parent)])},
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def _crash(job, storage, cut, *, operation="run"):
    with _child(job, storage, cut, operation=operation) as child:
        try:
            out, err = child.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            raise
    assert child.returncode == -signal.SIGKILL, (out, err)
    assert out.strip() == cut


def _events(job, kind, number):
    with closing(sqlite3.connect(job / "job.sqlite3")) as database:
        return [(event, json.loads(report)) for event, report in database.execute(
            "SELECT event,report FROM events WHERE kind = ? AND number = ? ORDER BY id", (kind, number),
        )]


@pytest.mark.parametrize("tamper", [
    "uid", "firmware", "foreign_loader", "same_name_without_launch", "changed_prefix", "empty_prefix",
])
def test_partial_install_refuses_unproven_cleanup(job_input, tamper):
    from flipper_hardware.jobs import create_job, recover_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "partial_upload")
    identity = dict(IDENTITY)
    device = OfflineDevice(storage, identity=identity)
    remote = device.local(REMOTE)
    if tamper == "uid":
        identity["hardware.uid"] = "8899aabbccddeeff"
    elif tamper == "firmware":
        identity["firmware.commit.hash"] = "ffffffff"
    elif tamper == "foreign_loader":
        device.loader.write_text("Foreign application")
    elif tamper == "same_name_without_launch":
        device.loader.write_text(NAME)
        remote.write_bytes(FAP.read_bytes())
    elif tamper == "changed_prefix":
        data = remote.read_bytes()
        remote.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    else:
        remote.write_bytes(b"")
    before = remote.read_bytes()
    result = recover_job(job, device_factory=device.factory)
    assert result["job_state"] == "NEEDS_OPERATOR"
    assert result["attempts"][0]["state"] == "INTERRUPTED"
    assert device.operations == ["claim"]
    assert remote.read_bytes() == before


def test_prefix_recovery_then_fresh_attempt_uses_frozen_bytes(job_input):
    from flipper_hardware.jobs import create_job, recover_job, resume_job

    spec, artifact, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "partial_upload")
    events = dict(_events(job, "attempt", 1))
    assert "install_finished" not in events
    intent = events["install_started"]["setup"]
    assert intent["install_intent"] == {"path": REMOTE, "sha256": hashlib.sha256(FAP.read_bytes()).hexdigest()}
    assert intent["remote"]["absent"] is True
    assert [root["path"] for root in intent["fixture_roots"] if root["absent"]] == [ROOT]
    spec.write_text("The original specification is no longer available.")
    artifact.unlink()
    device = OfflineDevice(storage)
    assert device.local(REMOTE).read_bytes() == FAP.read_bytes()[:512]
    recovered = recover_job(job, device_factory=device.factory)
    assert recovered["recoveries"][0]["state"] == "CLEAN"
    assert recovered["attempts"][0]["state"] == "INTERRUPTED"
    assert device.operations == ["claim", "uninstall"]
    assert not device.local(REMOTE).exists()
    device.operations.clear()
    finished = resume_job(job, device_factory=device.factory)
    assert finished["test_verdict"] == "PASS"
    assert [attempt["number"] for attempt in finished["attempts"]] == [1, 2]
    assert finished["attempts"][0]["state"] == "INTERRUPTED"
    assert device.operations == [
        "claim", "install", "launch", "free", "back", "remove_file", "remove_directory", "uninstall",
    ]
    assert not device.local(REMOTE).exists()
    assert not device.local(ROOT).exists()


def test_unknown_file_is_preserved_in_residual_root(job_input):
    from flipper_hardware.jobs import create_job, recover_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "app_started")
    device = OfflineDevice(storage)
    device.local(UNKNOWN).write_bytes(b"foreign")
    result = recover_job(job, device_factory=device.factory)
    assert result["job_state"] == "NEEDS_OPERATOR"
    assert result["attempts"][0]["state"] == "INTERRUPTED"
    assert device.local(UNKNOWN).read_bytes() == b"foreign"
    assert "install" not in device.operations and "launch" not in device.operations


def test_back_reserved_before_kill_is_never_respent(job_input):
    from flipper_hardware.jobs import create_job, recover_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "back_dispatched")
    device = OfflineDevice(storage)
    assert device.loader.read_text() == NAME
    result = recover_job(job, device_factory=device.factory)
    assert result["job_state"] == "NEEDS_OPERATOR"
    assert device.operations == ["claim"]
    assert device.loader.read_text() == NAME
    assert device.local(REMOTE).read_bytes() == FAP.read_bytes()


@pytest.mark.parametrize("cut", ["teardown_first_read", "uninstall_dispatched"])
@pytest.mark.parametrize(("expected", "verdict"), [("1024", "PASS"), ("2048", "FAIL")])
def test_verdict_survives_kill_during_teardown(job_input, expected, verdict, cut):
    from flipper_hardware.jobs import create_job, job_status, recover_job

    spec, _, job, storage = job_input
    manifest = json.loads(spec.read_text())
    manifest["case"]["assertions"][0]["expected"] = expected
    spec.write_text(json.dumps(manifest))
    create_job(spec, job)
    _crash(job, storage, cut)
    events = dict(_events(job, "attempt", 1))
    assert events["case_finished"]["test_verdict"] == verdict
    assert ("cleanup_uninstall_started" in events) == (cut == "uninstall_dispatched")
    assert "cleanup_uninstall_finished" not in events
    before = job_status(job)
    assert before["attempts"][0]["test_verdict"] == verdict
    device = OfflineDevice(storage)
    result = recover_job(job, device_factory=device.factory)
    assert result["recoveries"][0]["state"] == "CLEAN"
    assert result["attempts"][0]["state"] == "INTERRUPTED"
    assert result["attempts"][0]["test_verdict"] == verdict
    assert not device.local(REMOTE).exists() and not device.local(ROOT).exists()


def test_journal_failure_before_install_prevents_device_write(job_input, monkeypatch):
    from flipper_hardware.job_store import JobStore
    from flipper_hardware.jobs import create_job, run_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    device = OfflineDevice(storage)
    checkpoint = JobStore.checkpoint

    def fail_before_install(self, kind, number, event, report):
        if event == "install_started":
            raise sqlite3.OperationalError("simulated SQLite I/O error before install intent")
        return checkpoint(self, kind, number, event, report)

    monkeypatch.setattr(JobStore, "checkpoint", fail_before_install)
    result = run_job(job, device_factory=device.factory)
    assert result["test_verdict"] == "NOT_RUN"
    assert result["attempts"][0]["error"]["code"] == "journal_failed"
    assert device.operations == ["claim"]
    assert not device.local(REMOTE).exists()
    assert "install_started" not in [event for event, _ in _events(job, "attempt", 1)]


def test_live_job_lock_rejects_concurrent_recovery_and_releases_on_sigkill(job_input):
    from flipper_hardware.jobs import create_job, job_status, recover_job, run_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    with _child(job, storage, "hold_install") as child:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(child.stdout, selectors.EVENT_READ)
                assert selector.select(15), "child did not reach the install boundary"
                assert child.stdout.readline().strip() == "hold_install"
            assert job_status(job)["active"] is True
            device = OfflineDevice(storage)
            for contender in (run_job, recover_job):
                with pytest.raises(HarnessError) as caught:
                    contender(job, device_factory=device.factory)
                assert caught.value.code == "job_busy"
            assert device.operations == []
        finally:
            child.kill()
            _, err = child.communicate(timeout=15)
    assert child.returncode == -signal.SIGKILL, err
    assert job_status(job)["active"] is False
    result = recover_job(job, device_factory=device.factory)
    assert result["recoveries"][0]["state"] == "CLEAN"
    assert result["attempts"][0]["state"] == "INTERRUPTED"


def test_interrupted_recovery_consumes_recovery_and_attempt_budgets(job_input):
    from flipper_hardware.jobs import create_job, job_status, resume_job

    spec, _, job, storage = job_input
    create_job(spec, job, max_attempts=1, max_recoveries=1)
    _crash(job, storage, "app_started")
    _crash(job, storage, "back_dispatched", operation="recover")
    state = job_status(job)
    assert len(state["attempts"]) == len(state["recoveries"]) == 1
    device = OfflineDevice(storage)
    result = resume_job(job, device_factory=device.factory)
    assert len(result["attempts"]) == len(result["recoveries"]) == 1
    assert result["remaining_recoveries"] == 0
    assert result["error"]["code"] == "recovery_budget_exhausted"
    assert device.operations == []
    assert device.loader.read_text() == NAME


def test_corrupt_frozen_fap_rejected_before_claim(job_input):
    from flipper_hardware.jobs import create_job, run_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    frozen = [file for file in job.rglob("*.fap") if file.read_bytes() == FAP.read_bytes()]
    assert len(frozen) == 1
    frozen[0].chmod(0o600)
    frozen[0].write_bytes(b"changed frozen FAP")
    device = OfflineDevice(storage)
    with pytest.raises(HarnessError) as caught:
        run_job(job, device_factory=device.factory)
    assert caught.value.code == "job_input_changed"
    assert device.operations == []


@pytest.mark.parametrize("missing", ["remote", "install_intent"])
def test_missing_ownership_evidence_blocks_cleanup(job_input, missing):
    from flipper_hardware.jobs import create_job, recover_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "partial_upload")
    with closing(sqlite3.connect(job / "job.sqlite3")) as database, database:
        event_id, raw = database.execute(
            "SELECT id, report FROM events WHERE kind = 'attempt' ORDER BY id DESC LIMIT 1",
        ).fetchone()
        checkpoint = json.loads(raw)
        del checkpoint["setup"][missing]
        database.execute("UPDATE events SET report = ? WHERE id = ?", (json.dumps(checkpoint), event_id))
    device = OfflineDevice(storage)
    result = recover_job(job, device_factory=device.factory)
    assert result["job_state"] == "NEEDS_OPERATOR"
    assert device.operations == []
    assert device.local(REMOTE).read_bytes() == FAP.read_bytes()[:512]


def test_clean_recovery_cannot_reset_spent_attempt_budget(job_input):
    from flipper_hardware.jobs import create_job, resume_job

    spec, _, job, storage = job_input
    create_job(spec, job, max_attempts=1)
    _crash(job, storage, "partial_upload")
    device = OfflineDevice(storage)
    result = resume_job(job, device_factory=device.factory)
    assert result["error"]["code"] == "attempt_budget_exhausted"
    assert result["remaining_attempts"] == 0
    assert result["attempts"][0]["state"] == "INTERRUPTED"
    assert result["recoveries"][0]["state"] == "CLEAN"
    assert device.operations == ["claim", "uninstall"]


def test_kill_before_install_intent_reconciles_without_device_claim(job_input):
    from flipper_hardware.jobs import create_job, recover_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "preinstall_probe")
    assert "install_started" not in dict(_events(job, "attempt", 1))
    device = OfflineDevice(storage)
    result = recover_job(job, device_factory=device.factory)
    assert result["recoveries"][0]["state"] == "CLEAN"
    assert result["attempts"][0]["state"] == "INTERRUPTED"
    assert device.operations == []


@pytest.mark.parametrize("corruption", ["missing_actions", "empty_actions", "missing_original"])
def test_corrupt_recovery_cannot_reset_back_budget(job_input, corruption):
    from flipper_hardware.jobs import create_job, recover_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "app_started")
    _crash(job, storage, "back_dispatched", operation="recover")
    with closing(sqlite3.connect(job / "job.sqlite3")) as database, database:
        event_id, raw = database.execute(
            "SELECT id, report FROM events WHERE kind = 'recovery' ORDER BY id DESC LIMIT 1",
        ).fetchone()
        checkpoint = json.loads(raw)
        assert checkpoint["recovery_back_actions"]
        if corruption == "missing_original":
            del checkpoint["original_checkpoint"]
        elif corruption == "empty_actions":
            checkpoint["recovery_back_actions"] = []
        else:
            del checkpoint["recovery_back_actions"]
        database.execute("UPDATE events SET report = ? WHERE id = ?", (json.dumps(checkpoint), event_id))
    device = OfflineDevice(storage)
    result = recover_job(job, device_factory=device.factory)
    assert result["job_state"] == "NEEDS_OPERATOR"
    assert "back" not in device.operations
    assert device.loader.read_text() == NAME


def test_fresh_attempt_after_clean_recovery_still_requires_bound_device(job_input):
    from flipper_hardware.jobs import create_job, recover_job, resume_job

    spec, _, job, storage = job_input
    create_job(spec, job)
    _crash(job, storage, "partial_upload")
    device = OfflineDevice(storage)
    assert recover_job(job, device_factory=device.factory)["recoveries"][0]["state"] == "CLEAN"
    replacement = OfflineDevice(storage, identity={**IDENTITY, "hardware.uid": "8899aabbccddeeff"})
    result = resume_job(job, device_factory=replacement.factory)
    assert result["status"] == "ERROR"
    assert result["attempts"][0]["state"] == "INTERRUPTED"
    assert replacement.operations == ["claim"]
    assert not replacement.local(REMOTE).exists()
