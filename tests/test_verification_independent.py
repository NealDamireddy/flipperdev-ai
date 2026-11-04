"""Adversarial offline checks of the standalone entry point."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from flipper_hardware import HarnessError, cli
from flipper_hardware.runner import run_case
from flipper_hardware.verification import verify


ROOT = "/ext/apps_data/hw_verify_review"
REMOTE = "/ext/apps/Tools/hw_verify_review.fap"
COUNTER_FAP = Path(__file__).resolve().parents[1] / "evidence/live_wrapper_build_v1/hw_verify_counter.fap"


@pytest.fixture
def spec(tmp_path):
    artifact = tmp_path / "fixture.fap"
    artifact.write_bytes(COUNTER_FAP.read_bytes())
    return {
        "version": 1,
        "name": "standalone independent fixture",
        "app": {
            "artifact": artifact.name,
            "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            "remote": REMOTE,
        },
        "fixture_roots": [ROOT],
        "cleanup": {"files": [], "directories": [ROOT], "back_presses": 0},
        "case": {
            "version": 1,
            "name": "diagnostic observation",
            "steps": [{"id": "loader", "action": "command", "args": {"name": "loader info"}}],
            "assertions": [],
        },
    }


@pytest.mark.parametrize(("bad_input", "error_fragment"), [
    ("case_action", "late action"),
    ("fap_digest", "differs from app.sha256"),
    ("foreign_cleanup", "configured fixture namespace"),
    ("bool_back_limit", "must be an integer"),
    ("fat_alias", "duplicate paths"),
])
def test_invalid_manifest_has_no_device_or_build(
    tmp_path, monkeypatch, capsys, spec, bad_input, error_fragment,
):
    from flipper_hardware import verification

    attempts = []

    def record_attempt(*args, **kwargs):
        attempts.append((args, kwargs))
        raise AssertionError("invalid manifest reached build or hardware")

    monkeypatch.setattr(verification, "Device", record_attempt)
    monkeypatch.setattr(verification, "build_app", record_attempt)
    if bad_input == "case_action":
        spec["case"]["steps"].append({"id": "late", "action": "shell", "args": {"command": "whoami"}})
    elif bad_input == "fap_digest":
        spec["app"]["sha256"] = "0" * 64
    elif bad_input == "foreign_cleanup":
        spec["cleanup"]["directories"].append("/ext/apps_data/unrelated")
    elif bad_input == "fat_alias":
        spec["cleanup"]["directories"] += [ROOT + "/Child", ROOT + "/child"]
    else:
        spec["cleanup"]["back_presses"] = True
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    assert cli.main(["verify", str(path), "--evidence-dir", str(tmp_path / "evidence")]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "ERROR"
    assert error_fragment in result["error"]["message"]
    assert attempts == []


def test_case_v2_rejects_late_forward_screen_reference(tmp_path, spec):
    case = spec["case"]
    case["version"] = 2
    case["steps"] += [
        {"id": "before", "action": "screenshot", "args": {}},
        {"id": "after", "action": "screenshot", "args": {}},
    ]
    case["assertions"] = [{
        "step": "before", "check": "screen_region_equals",
        "expected": {"step": "after", "x": 0, "y": 0, "width": 128, "height": 64},
    }]
    path = tmp_path / "case.json"
    path.write_text(json.dumps(case))

    def unexpected_claim(*args, **kwargs):
        pytest.fail("case with forward screenshot reference attempted a claim")

    report = run_case(path, tmp_path / "runner-evidence", device_factory=unexpected_claim)
    assert report["status"] == "ERROR"
    assert "earlier screenshot" in report["error"]["message"]


@pytest.mark.parametrize("stale", [False, True])
def test_case_v2_file_assertion_uses_fresh_bytes_not_metadata(tmp_path, spec, stale):
    remote = "/ext/apps_data/hw_verify_coach_normal/saved.bin"
    content = b"\x01\x02\x03\x00"
    expected = hashlib.sha256(content).hexdigest()

    class FakeDevice:
        def __init__(self, port, evidence_dir, timeout):
            self.raw = evidence_dir / "settings.bin"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def probe(self):
            if stale:
                self.raw.write_bytes(content)
            return {"status": "ok", "identity": {"serial": "offline fixture"}}

        def read_fixture(self, remote_path):
            assert remote_path == remote
            if not stale:
                self.raw.write_bytes(b"\x02\x02\x03\x00")
            return {"status": "ok", "sha256": expected, "raw": {"path": str(self.raw)}}

    case = spec["case"]
    case.update(version=2, steps=[
        {"id": "settings", "action": "read_fixture", "args": {"remote_path": remote}},
    ], assertions=[{"step": "settings", "check": "file_sha256", "expected": expected}])
    path = tmp_path / "case.json"
    path.write_text(json.dumps(case))
    report = run_case(path, tmp_path / "runner-evidence", device_factory=FakeDevice)
    assert report["status"] == ("ERROR" if stale else "FAIL")
    assert report["assertions"][0]["status"] == report["status"]


def test_validate_is_offline_for_a_valid_project(tmp_path, monkeypatch, capsys, spec):
    from flipper_hardware import verification

    def unexpected(*args, **kwargs):
        pytest.fail("validate attempted hardware or a build")

    project = tmp_path / "project"
    project.mkdir()
    (project / "application.fam").write_text("# Fake project, validation cannot execute this")
    spec["app"] = {"project": project.name, "remote": REMOTE}
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    monkeypatch.setattr(verification, "Device", unexpected)
    monkeypatch.setattr(verification, "build_app", unexpected)
    assert cli.main(["validate", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "OK"


class OfflineLifecycle:
    """A leased storage and loader model with independently checked mutations."""

    def __init__(self, *, occupied=None, cleanup_fails=False, action_fails=False):
        self.operations = []
        self.storage = {occupied: b"preexisting"} if occupied else {}
        self.application = None
        self.cleanup_fails = cleanup_fails
        self.action_fails = action_fails
        self.cleanup_errors = []
        self.session_events = []
        self.last_reply = None
        self.leased = False

    def factory(self, port, directory, *, timeout, fixture_roots):
        assert tuple(fixture_roots) == (ROOT,)
        self.directory = directory
        return self

    def __enter__(self):
        assert not self.leased
        self.leased = True
        self.operations.append("claim")
        return self

    def __exit__(self, *exc):
        self.operations.append("release")
        self.session_events.append({"event": "released"})
        self.leased = False

    def probe(self):
        assert self.leased
        self.operations.append("probe")
        return {"status": "ok", "identity": {"serial": "independent offline fixture"}}

    def command(self, name):
        assert self.leased
        if name == "loader info":
            return {"status": "ok", "parsed": {"application": self.application}}
        self.operations.append("diagnostic")
        if self.action_fails:
            raise HarnessError("fake_case_io", "diagnostic failed independently")
        return {"status": "ok", "output": "free heap: 1024"}

    def _enter_rpc(self):
        assert self.leased
        return self

    def storage_stat(self, path):
        self.operations.append(("stat", path))
        present = path in self.storage
        self.last_reply = SimpleNamespace(command_id=len(self.operations), status=0 if present else 7)
        return ("file", len(self.storage[path])) if present else None

    def install(self, artifact, remote):
        assert self.leased and remote not in self.storage
        assert self.application is None
        self.operations.append("install")
        data = artifact.read_bytes()
        self.storage[remote] = data
        return {"status": "ok", "verified": True, "remote_path": remote,
                "application": "HW Verify Counter",
                "sha256": hashlib.sha256(data).hexdigest(),
                "remote_md5": hashlib.md5(data, usedforsecurity=False).hexdigest()}

    def download(self, path, limit):
        assert self.leased and len(self.storage[path]) <= limit
        return self.storage[path]

    def launch(self, remote):
        assert self.leased and self.application is None
        self.application = "HW Verify Counter"
        self.operations.append("launch")
        return {"status": "ok", "remote_path": remote, "application": self.application,
                "installed_this_session": True,
                "remote_md5": hashlib.md5(self.storage[remote], usedforsecurity=False).hexdigest()}

    def press(self, key, kind="short"):
        assert self.leased and self.application == "HW Verify Counter"
        self.operations.append(("press", key))
        if key == "back":
            self.application = None
        return {"status": "ok"}

    def remove_fixture_directory(self, path):
        assert self.leased and self.application is None
        self.operations.append(("remove_directory", path))
        if self.cleanup_fails:
            raise HarnessError("fake_cleanup_io", "directory cleanup failed independently")
        return {"status": "ok", "verified_absent": path not in self.storage}

    def uninstall(self, path, sha):
        assert self.leased and self.application is None
        self.operations.append("uninstall")
        assert hashlib.sha256(self.storage[path]).hexdigest() == sha
        del self.storage[path]
        return {"status": "ok", "verified_absent": True}


@pytest.mark.parametrize("occupied", [REMOTE, ROOT])
def test_preexisting_path_preserved_even_if_case_would_observe(tmp_path, spec, occupied):
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    device = OfflineLifecycle(occupied=occupied)
    report = verify(path, tmp_path / "evidence", device_factory=device.factory)
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == "preexisting_path"
    assert report["test_verdict"] == "NOT_RUN"
    assert device.storage == {occupied: b"preexisting"}
    assert device.operations == ["claim", "probe", ("stat", REMOTE), ("stat", ROOT), "release"]


@pytest.mark.parametrize(
    ("expected", "case_error", "cleanup_error", "status", "test_verdict"),
    [
        (None, False, False, "OBSERVATION", "OBSERVATION"),
        ("1024", False, False, "PASS", "PASS"),
        ("2048", False, False, "FAIL", "FAIL"),
        ("2048", False, True, "ERROR", "FAIL"),
        ("1024", True, True, "ERROR", "ERROR"),
    ],
)
def test_one_lease_preserves_test_outcome_and_attempts_remaining_cleanup(
    tmp_path, spec, expected, case_error, cleanup_error, status, test_verdict,
):
    case = spec["case"]
    case["steps"] = [{"id": "diagnostic", "action": "command", "args": {"name": "free"}}]
    if expected:
        case["assertions"] = [{"step": "diagnostic", "check": "output_contains", "expected": expected}]
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    device = OfflineLifecycle(cleanup_fails=cleanup_error, action_fails=case_error)
    evidence = tmp_path / "evidence"
    report = verify(path, evidence, device_factory=device.factory)
    assert report["status"] == status
    assert report["test_verdict"] == test_verdict
    assert device.operations[:4] == ["claim", "probe", ("stat", REMOTE), ("stat", ROOT)]
    lifecycle = [op for op in device.operations if not (isinstance(op, tuple) and op[0] == "stat")]
    assert lifecycle == [
        "claim", "probe", "install", "diagnostic", ("remove_directory", ROOT), "uninstall", "release",
    ]
    assert not device.storage
    assert report["connection"]["after"] == "released"
    assert json.loads((evidence / "report.json").read_text()) == report
    assert {a["path"]: a["sha256"] for a in report["artifacts"]}["spec.json"] == hashlib.sha256(
        path.read_bytes(),
    ).hexdigest()
    if cleanup_error:
        assert [error["code"] for error in report["cleanup_errors"]] == ["fake_cleanup_io"]
    if case_error:
        assert report["error"]["code"] == "fake_case_io"


@pytest.mark.parametrize("budget", [0, 1])
def test_owned_app_back_budget_and_idle_guard(tmp_path, spec, budget):
    spec["cleanup"]["back_presses"] = budget
    spec["case"]["steps"] = [{"id": "launch", "action": "launch", "args": {"remote": REMOTE}}]
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    device = OfflineLifecycle()
    report = verify(path, tmp_path / "evidence", device_factory=device.factory)
    assert device.operations.count(("press", "back")) == budget
    assert report["test_verdict"] == "OBSERVATION"
    if budget:
        assert report["status"] == "OBSERVATION"
        assert device.storage == {}
    else:
        assert report["status"] == "ERROR"
        assert "app_close_failed" in {entry["code"] for entry in report["cleanup_errors"]}
        assert ("remove_directory", ROOT) not in device.operations
        assert "uninstall" not in device.operations
        assert device.storage[REMOTE] == COUNTER_FAP.read_bytes()
    assert device.operations[-1] == "release"


def test_preexisting_foreign_loader_refuses_all_input_and_mutation(tmp_path, spec):
    spec["cleanup"]["back_presses"] = 4
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    device = OfflineLifecycle()
    device.application = "Unrelated application"
    report = verify(path, tmp_path / "evidence", device_factory=device.factory)
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == "app_busy"
    assert device.application == "Unrelated application"
    assert device.operations == ["claim", "probe", "release"]
