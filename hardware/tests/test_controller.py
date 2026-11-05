import json
from pathlib import Path

import pytest

from flipper_hardware import controller
from flipper_hardware.cli import main
from test_jobs import PinnedDevice
from test_verification import spec  # noqa: F401 (fixture)


class ScriptedProvider:
    def __init__(self, proposal=None, analysis=None):
        self.proposal = proposal or {"rationale": "Preserve the contract", "steps": [], "assertions": []}
        self.analysis = analysis
        self.calls = []

    def complete(self, phase, context, evidence_dir, timeout):
        self.calls.append((phase, context, evidence_dir, timeout))
        if phase == "proposal":
            return self.proposal
        return self.analysis or {"summary": "Observed assertion outcome", "findings": [
            {"observation": "Recorded assertion result", "evidence": ["assertion-001"]},
        ], "next_action": "stop"}


def _make(tmp_path, spec, *, budgets=None, source=False):
    base = tmp_path / "spec.json"
    base.write_text(json.dumps(spec))
    code = tmp_path / "counter.c"
    code.write_text("source snapshot")
    path = tmp_path / "objective.json"
    objective = {"version": 1, "objective": "Verify fixed contract", "spec": base.name,
                 "context_files": [code.name], "budgets": budgets or {}}
    path.write_text(json.dumps(objective))
    directory = tmp_path / "controller"
    if not source:
        assert controller.create_controller(path, directory)["controller_state"] == "READY"
    return directory, path, code, base


def test_negative_retains_baseline_and_cited_observation(tmp_path, spec):
    directory, path, code, base = _make(tmp_path, spec)
    code.unlink()
    base.unlink()
    path.unlink()
    (tmp_path / "counter.fap").unlink()
    fake = PinnedDevice()
    provider = ScriptedProvider(proposal={"rationale": "Observe extra free output", "steps": [
        {"id": "extra", "action": "command", "args": {"name": "free"}},
    ], "assertions": []})
    result = controller.run_controller(directory, provider=provider, device_factory=fake.factory)
    assert result["status"] == result["test_verdict"] == result["controller_state"] == "FAIL"
    assert result["job"]["attempts"][0]["state"] == "FAIL"
    assert not fake.remote
    assert [p[0] for p in provider.calls] == ["proposal", "analysis"]
    assert provider.calls[0][1]["inputs"]["input-001"]["text"] == "source snapshot"
    proposal = json.loads((directory / result["proposal"]["path"]).read_text())
    assert proposal["case"]["steps"][:-1] == spec["case"]["steps"]
    assert proposal["case"]["assertions"] == spec["case"]["assertions"]
    analysis_context = json.loads((directory / result["model_calls"][1]["context"]["path"]).read_text())
    assert analysis_context["evidence"]["assertion-001"]["status"] == "FAIL"
    assert analysis_context["evidence"]["assertion-001"]["observed"] == "different"
    assert PinnedDevice.uid not in json.dumps(analysis_context)
    assert str(tmp_path) not in json.dumps(analysis_context)
    assert controller.resume_controller(directory, provider=provider, device_factory=fake.factory) == result


def test_analysis_failure_never_hides_hardware_verdict(tmp_path, spec):
    directory, *_ = _make(tmp_path, spec)
    fake = PinnedDevice()
    provider = ScriptedProvider(analysis={
        "summary": "Incorrectly claims success", "findings": [
            {"observation": "Made up", "evidence": ["nonexistent"]},
        ], "next_action": "stop",
    })
    result = controller.run_controller(directory, provider=provider, device_factory=fake.factory)
    assert result["status"] == "FAIL"
    assert result["controller_state"] == "MODEL_ERROR"
    assert result["analysis"] is None
    assert result["model_calls"][-1]["state"] == "ERROR"
    repaired = controller.resume_controller(directory, provider=ScriptedProvider(), device_factory=fake.factory)
    assert repaired["controller_state"] == "FAIL"
    assert len(repaired["job"]["attempts"]) == 1
    assert fake.calls.count("install") == 1


def test_scope_and_wait_rejected_before_job(tmp_path, spec):
    directory, *_ = _make(tmp_path, spec, budgets={"max_wait_seconds": 1})
    provider = ScriptedProvider(proposal={"rationale": "test scope", "steps": [
        {"id": "extra", "action": "wait", "args": {"seconds": 2}},
    ], "assertions": []})
    result = controller.run_controller(directory, provider=provider)
    assert result["controller_state"] == "MODEL_ERROR"
    assert "max_wait_seconds" in result["error"]["message"]
    assert not (directory / "job").exists()
    illegal = ScriptedProvider(proposal={"rationale": "test scope", "steps": [
        {"id": "extra", "action": "remove_fixture_file", "args": {"remote_path": spec["cleanup"]["files"][0],
         "expected_sha256": "0" * 64}},
    ], "assertions": []})
    result = controller.resume_controller(directory, provider=illegal)
    assert "cannot mutate fixture" in result["error"]["message"]
    assert not (directory / "job").exists()
    blocked = controller.resume_controller(directory, provider=provider)
    assert blocked["error"]["code"] == "model_budget_exhausted"
    assert len(provider.calls) == 1


def test_build_source_freezes_once_and_cli_status(tmp_path, spec, capsys):
    project = tmp_path / "project"
    project.mkdir()
    (project / "application.fam").write_text("App()")
    original_artifact = tmp_path / spec["app"]["artifact"]
    artifact_hash = spec["app"]["sha256"]
    spec["app"] = {"project": project.name, "remote": spec["app"]["remote"]}
    directory, objective, *_ = _make(tmp_path, spec, source=True)
    builds = []

    def build(path, ufbt, sdk, evidence, *, timeout):
        assert (path, ufbt, sdk, timeout) == (project, "ufbt", "sdk", 17)
        evidence.mkdir()
        (evidence / "output.fap").write_bytes(original_artifact.read_bytes())
        builds.append(path)
        return {"status": "BUILT", "fap": {"path": "output.fap", "sha256": artifact_hash}}

    controller.create_controller(objective, directory, ufbt="ufbt", sdk_dir="sdk",
                                 build_factory=build, build_timeout=17)
    (project / "application.fam").unlink()
    assert main(["controller-status", str(directory)]) == 0
    assert json.loads(capsys.readouterr().out)["controller_state"] == "READY"
    result = controller.run_controller(directory, provider=ScriptedProvider(), device_factory=PinnedDevice().factory)
    assert result["job"]["manifest"]["artifact"]["sha256"] == artifact_hash
    assert builds == [project]


def test_bounded_model_error_requires_explicit_resume(tmp_path, spec):
    directory, *_ = _make(tmp_path, spec, budgets={"model_calls": 2, "model_timeout": 4})

    class Quota:
        def complete(self, phase, context, evidence_dir, timeout):
            assert timeout == 4
            raise RuntimeError("quota exceeded")

    result = controller.run_controller(directory, provider=Quota())
    assert result["controller_state"] == "MODEL_ERROR"
    assert result["model_calls"][0]["state"] == "ERROR"
    never = ScriptedProvider()
    assert controller.run_controller(directory, provider=never)["remaining_model_calls"] == 1
    assert controller.resume_controller(directory, provider=never)["error"]["code"] == "model_budget_exhausted"
    assert never.calls == []
    assert not (directory / "job").exists()
