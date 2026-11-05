import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from flipper_hardware.verification import verify


REMOTE = "/ext/apps/Tools/hw_verify_lifecycle.fap"
ROOT = "/ext/apps_data/hw_verify_lifecycle"
FILE = f"{ROOT}/cache/file.bin"
FAP = Path(__file__).resolve().parents[1] / "evidence/live_wrapper_build_v1/hw_verify_counter.fap"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ok(**fields):
    return {"status": "ok", **fields}


@pytest.fixture
def spec(tmp_path):
    artifact = tmp_path / "counter.fap"
    artifact.write_bytes(FAP.read_bytes())
    return {
        "version": 1, "name": "Lifecycle", "fixture_roots": [ROOT],
        "app": {"artifact": artifact.name, "sha256": sha(artifact.read_bytes()), "remote": REMOTE},
        "cleanup": {"files": [FILE], "directories": [ROOT, f"{ROOT}/cache"], "back_presses": 2},
        "case": {
            "version": 1, "name": "exercise owned app",
            "steps": [
                {"id": "launch", "action": "launch", "args": {"remote": REMOTE}},
                {"id": "check", "action": "command", "args": {"name": "free"}},
                {"id": "later", "action": "command", "args": {"name": "free"}},
            ],
            "assertions": [{"step": "check", "check": "output_equals", "expected": "expected"}],
        },
    }


def run(tmp_path, spec, device_factory, **kwargs):
    source = tmp_path / "spec.json"
    source.write_text(json.dumps(spec))
    return verify(source, tmp_path / "receipt", device_factory=device_factory, **kwargs)


class FakeDevice:
    def __init__(self, *, interrupt_install=False, stuck=False, app_mismatch=False, residue=False, delayed_exit=False):
        self.interrupt_install = interrupt_install
        self.stuck = stuck
        self.app_mismatch = app_mismatch
        self.residue = residue
        self.delayed_exit = delayed_exit
        self.exit_reads = 0
        self.remote = {}
        self.calls = []
        self.app = None
        self.session_events = []

    def factory(self, port, directory, *, timeout, fixture_roots):
        assert fixture_roots == [ROOT]
        self.directory = directory
        return self

    def __enter__(self):
        self.calls.append("claim")
        return self

    def __exit__(self, *exc):
        self.calls.append("release")
        self.session_events.append({"event": "released"})

    def probe(self):
        return ok(identity={"serial": "simulation"})

    def command(self, name):
        if name == "loader info":
            if self.exit_reads:
                self.exit_reads -= 1
                if not self.exit_reads:
                    self.app = None
            return ok(parsed={"application": self.app})
        return ok(output="different")

    def _enter_rpc(self):
        return self

    def storage_stat(self, path):
        self.last_reply = SimpleNamespace(command_id=1, status=0 if path in self.remote else 7)
        if path not in self.remote:
            return None
        data = self.remote[path]
        return ("directory", 0) if data is None else ("file", len(data))

    def download(self, path, limit):
        return self.remote[path]

    def install(self, artifact, remote):
        checkpoint = json.loads((self.directory / "report.json").read_text())
        assert checkpoint["setup"]["remote"]["absent"]
        assert checkpoint["setup"]["fixture_roots"][0]["absent"]
        assert checkpoint["phase"] == "install"
        assert artifact.parent == self.directory and not artifact.stat().st_mode & 0o222
        self.remote[remote] = data = artifact.read_bytes()
        self.calls.append("install")
        if self.interrupt_install:
            raise KeyboardInterrupt
        return ok(verified=True, remote_path=remote, sha256=sha(data), application="HW Verify Counter",
                  remote_md5=hashlib.md5(data, usedforsecurity=False).hexdigest())

    def launch(self, remote):
        self.remote.update({ROOT: None, f"{ROOT}/cache": None, FILE: b"owned"})
        if self.residue:
            self.remote[f"{ROOT}/cache/unknown"] = b"never delete"
        self.app = "Different app" if self.app_mismatch else "HW Verify Counter"
        return ok(remote_path=remote, application=self.app, installed_this_session=True,
                  remote_md5=hashlib.md5(self.remote[remote], usedforsecurity=False).hexdigest())

    def press(self, key, kind="short"):
        assert self.app == "HW Verify Counter"
        self.calls.append(key)
        if self.delayed_exit:
            self.exit_reads = 2
        elif not self.stuck:
            self.app = None
        return ok()

    def read_fixture(self, path):
        self.calls.append(("read", path))
        data = self.remote[path]
        (self.directory / "fixture.bin").write_bytes(data)
        return ok(remote_path=path, sha256=sha(data))

    def remove_fixture_file(self, path, digest):
        assert self.app is None
        assert digest == sha(self.remote[path])
        self.calls.append(("remove_file", path))
        del self.remote[path]
        return ok(verified=True)

    def remove_fixture_directory(self, path):
        assert self.app is None
        self.calls.append(("remove_dir", path))
        if any(other.startswith(path + "/") for other in self.remote):
            raise ValueError("directory contains unlisted files")
        self.remote.pop(path, None)
        return ok(verified_absent=True)

    def uninstall(self, path, digest):
        assert self.app is None
        assert digest == sha(self.remote[path])
        self.calls.append("uninstall")
        del self.remote[path]
        return ok(verified_absent=True)


def test_build_failure_finishes_without_device_claim(tmp_path, spec):
    project = tmp_path / "project"
    project.mkdir()
    (project / "application.fam").write_text("App()")
    spec["app"] = {"project": "project", "remote": REMOTE}

    def builder(project_dir, ufbt, sdk, evidence_dir, *, timeout):
        assert project_dir == project
        assert (ufbt, sdk, timeout) == ("local-ufbt", "local-sdk", 17)
        assert evidence_dir == tmp_path / "receipt/build"
        return {"status": "ERROR", "error": {"code": "build_failed", "message": "compiler failure"}}

    def no_device(*args, **kwargs):
        pytest.fail("build failure reached hardware")

    report = run(tmp_path, spec, no_device, ufbt="local-ufbt", sdk_dir="local-sdk",
                 build_timeout=17, build_factory=builder)
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == "build_failed"
    assert report["connection"]["after"] == "unclaimed"
    assert all(step["status"] == "SKIPPED" for step in report["steps"])


def test_late_illegal_launch_fails_before_hardware(tmp_path, spec):
    spec["case"]["steps"][-1] = {
        "id": "later", "action": "launch", "args": {"remote": "/ext/apps/Tools/hw_verify_other.fap"},
    }

    def no_device(*args, **kwargs):
        pytest.fail("invalid case reached hardware")

    report = run(tmp_path, spec, no_device)
    assert report["status"] == "ERROR"
    assert "only the specified app" in report["error"]["message"]


def test_assertion_failure_still_closes_and_removes_only_declared_paths(tmp_path, spec):
    device = FakeDevice()
    report = run(tmp_path, spec, device.factory)
    assert report["status"] == report["test_verdict"] == "FAIL"
    assert [step["status"] for step in report["steps"]] == ["OK", "OK", "SKIPPED"]
    assert device.calls == [
        "claim", "install", "back", ("read", FILE), ("remove_file", FILE),
        ("remove_dir", f"{ROOT}/cache"), ("remove_dir", ROOT), "uninstall", "release",
    ]
    assert not device.remote
    assert not report["cleanup_errors"]
    assert "Overall status **FAIL**" in (tmp_path / "receipt/summary.md").read_text()
    assert "fixture.bin" in {record["path"] for record in report["artifacts"]}


def test_unknown_fixture_contents_are_retained_and_fail_cleanup(tmp_path, spec):
    device = FakeDevice(residue=True)
    spec["case"]["assertions"][0]["expected"] = "different"
    report = run(tmp_path, spec, device.factory)
    assert report["status"] == "ERROR"
    assert report["test_verdict"] == "PASS"
    assert device.remote[f"{ROOT}/cache/unknown"] == b"never delete"
    assert REMOTE not in device.remote
    assert {error["action"] for error in report["cleanup_errors"]} == {
        "remove_directory", "check_fixture_root",
    }


def test_interrupted_install_attempts_only_hash_matched_uninstall(tmp_path, spec):
    device = FakeDevice(interrupt_install=True)
    report = run(tmp_path, spec, device.factory)
    assert report["status"] == "ERROR" and report["error"]["code"] == "cancelled"
    assert report["test_verdict"] == "NOT_RUN"
    assert device.calls == ["claim", "install", "uninstall", "release"]


@pytest.mark.parametrize(("app_mismatch", "back_count"), [(True, 0), (False, 2)])
def test_cleanup_never_presses_for_wrong_app_or_exceeds_budget(tmp_path, spec, app_mismatch, back_count):
    device = FakeDevice(app_mismatch=app_mismatch, stuck=True)
    report = run(tmp_path, spec, device.factory)
    assert report["status"] == "ERROR"
    assert device.calls.count("back") == back_count
    assert "uninstall" not in device.calls
    assert REMOTE in device.remote
    assert device.calls[-1] == "release"


def test_no_assertions_is_observation(tmp_path, spec):
    spec["case"]["assertions"] = []
    device = FakeDevice()
    report = run(tmp_path, spec, device.factory)
    assert report["status"] == report["test_verdict"] == "OBSERVATION"


def test_cleanup_waits_for_delayed_exit_without_extra_back(tmp_path, spec):
    spec["cleanup"]["back_presses"] = 1
    device = FakeDevice(delayed_exit=True)
    report = run(tmp_path, spec, device.factory)
    assert report["status"] == "FAIL"
    assert device.calls.count("back") == 1
    assert not report["cleanup_errors"]


def test_root_requires_explicit_cleanup(tmp_path, spec):
    spec["cleanup"]["directories"].remove(ROOT)

    def no_device(*args, **kwargs):
        pytest.fail("incomplete cleanup reached hardware")

    report = run(tmp_path, spec, no_device)
    assert report["status"] == "ERROR"
    assert "must declare every fixture root" in report["error"]["message"]
