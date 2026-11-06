"""Contract-role trust boundaries; no device or live reasoning calls."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from flipper_hardware.contract_agents import (
    CONTRACT_CITATIONS, EVIDENCE_CITATIONS, author_context, evidence_context,
    review_context, validate_authored_contract, validate_contract_review,
    validate_evidence_review,
)
from flipper_hardware.policy import CHECK_IDS
from flipper_hardware.reasoning import CodexProvider
from test_reasoning import fake_cli

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def plan(tmp_path):
    spec = json.loads((ROOT / "cases/counter.required.verify.json").read_text())
    data = (ROOT / "tests/fixtures/hw_verify_counter.fap").read_bytes()
    (tmp_path / "app.fap").write_bytes(data)
    spec["app"] = {"artifact": "app.fap", "sha256": hashlib.sha256(data).hexdigest(), "remote": spec["app"]["remote"]}
    baseline = deepcopy(spec)
    baseline["version"] = 1
    del baseline["acceptance"]
    return baseline, spec, tmp_path


def response(refs, decision="APPROVE"):
    return {"decision": decision, "summary": "The frozen evidence supports this result",
            "findings": [{"observation": "Observed checks and scope match the contract", "evidence": sorted(refs)}]}


def test_author_can_only_add_acceptance_and_version(plan):
    baseline, expected, base = plan
    original = deepcopy(baseline)
    result = validate_authored_contract({"rationale": "The selected screen changes after OK", "acceptance": expected["acceptance"]}, baseline, base)
    assert result == expected and baseline == original
    result["case"]["steps"].clear()
    assert baseline == original


@pytest.mark.parametrize("extra", ["case", "app", "cleanup", "status", "version"])
def test_author_cannot_inject_replacement_baseline(plan, extra):
    baseline, expected, base = plan
    item = {"rationale": "wrong", "acceptance": expected["acceptance"], extra: {}}
    with pytest.raises(ValueError):
        validate_authored_contract(item, baseline, base)


@pytest.mark.parametrize("mutation", ["unknown_policy", "bad_step", "no_change", "wrong_assertion", "bool_deadline"])
def test_author_binding_independently_validated(plan, mutation):
    baseline, spec, base = plan
    part = deepcopy(spec["acceptance"])
    if mutation == "unknown_policy": part["policy"] = "skip_checks"
    if mutation == "bad_step": part["contract"]["readiness"]["launch"] = "does_not_exist"
    if mutation == "no_change": part["contract"]["responsiveness"]["after"] = "zero"
    if mutation == "wrong_assertion": part["contract"]["readiness"]["assertions"] = [1]
    if mutation == "bool_deadline": part["contract"]["exit"]["deadline_ms"] = True
    with pytest.raises(ValueError):
        validate_authored_contract({"rationale": "invalid binding", "acceptance": part}, baseline, base)


def test_author_guidance_disambiguates_after_only_assertion_references(plan):
    from flipper_hardware.reasoning import _prompt
    baseline, spec, base = plan
    context = author_context(baseline, "test response", [])
    rules = context["contract_rules"]
    assert "responsiveness.after" in rules["responsiveness_assertions"]
    assert "never include a before-observation index" in rules["responsiveness_assertions"]
    assert "readiness.observation" in rules["readiness_assertions"]
    assert "exit.observation" in rules["exit_assertions"]
    context["validation_feedback"] = {"code": "invalid_contract", "message": "assertion must refer to its declared observation"}
    prompt = _prompt("contract_author", context).decode()
    assert "never to responsiveness.before" in prompt
    assert "correct only the invalid bindings or deadlines" in prompt
    wrong = deepcopy(spec["acceptance"])
    wrong["contract"]["responsiveness"]["assertions"].insert(0, 0)
    original = deepcopy(baseline)
    with pytest.raises(ValueError, match="declared observation"):
        validate_authored_contract({"rationale": "incorrect before reference", "acceptance": wrong}, baseline, base)
    assert baseline == original
    assert validate_authored_contract({"rationale": "only after references", "acceptance": spec["acceptance"]}, baseline, base) == spec
    assert baseline == original


def test_author_requires_uncontracted_v1_input(plan):
    baseline, spec, base = plan
    for invalid in (spec, {**baseline, "version": True}, {**baseline, "acceptance": spec["acceptance"]}):
        with pytest.raises(ValueError): author_context(invalid, "test", [])
        with pytest.raises(ValueError): validate_authored_contract({"rationale": "a", "acceptance": spec["acceptance"]}, invalid, base)


def test_review_has_resolved_roles_source_and_no_author_rationale(plan):
    _, spec, _ = plan
    text = "OK changes the counter."
    inputs = [{"id": "input-001", "name": "source.c", "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest()}]
    context = review_context(spec, "verify increment", inputs)
    assert context["evidence"]["contract-readiness"]["steps"]["launch"]["action"] == "launch"
    assert context["evidence"]["contract-responsiveness"]["assertions"][0]["index"] == 1
    assert context["inputs"] == inputs
    assert "rationale" not in json.dumps(context)
    context["spec"]["case"]["steps"].clear()
    assert spec["case"]["steps"]


def test_context_rejects_forged_source_input_hash(plan):
    baseline, _, _ = plan
    with pytest.raises(ValueError, match="hash"):
        author_context(baseline, "test", [{"id": "input-001", "name": "source", "text": "changed", "sha256": "0" * 64}])


def test_contract_review_requires_citations_and_complete_approval(plan):
    _, spec, _ = plan
    context = review_context(spec, "test", [])
    approved = response(CONTRACT_CITATIONS)
    assert validate_contract_review(approved, context) == approved
    rejected = response(["policy"], "REJECT")
    assert validate_contract_review(rejected, context)["decision"] == "REJECT"
    for invalid in (response(["policy"]), response(["invented"]), {**approved, "status": "PASS"}, {**approved, "findings": []}):
        with pytest.raises(ValueError): validate_contract_review(invalid, context)
    unknown = deepcopy(approved); unknown["findings"][0]["evidence"].append("invented")
    with pytest.raises(ValueError): validate_contract_review(unknown, context)
    empty = deepcopy(approved); empty["findings"][0]["evidence"] = []
    with pytest.raises(ValueError): validate_contract_review(empty, context)


def test_reviews_are_phase_bound_and_cannot_claim_pass(plan):
    _, spec, _ = plan
    context = review_context(spec, "test", [])
    with pytest.raises(ValueError): validate_evidence_review(response(CONTRACT_CITATIONS), context)
    with pytest.raises(ValueError): validate_contract_review({**response(CONTRACT_CITATIONS), "decision": "PASS"}, context)


def report():
    return {
        "status": "FAIL", "test_verdict": "FAIL", "acceptance_verdict": "FAIL", "phase": "finished",
        "acceptance": {"verdict": "FAIL", "checks": [{"id": key, "status": "FAIL" if key == "responsiveness" else "PASS"} for key in CHECK_IDS]},
        "cleanup": {"actions": [{"action": "uninstall", "verified_absent": True}]}, "cleanup_errors": [],
        "connection": {"after": "released"}, "session_events": [{"event": "released"}],
        "assertions": [{"step": "one", "check": "pixels", "status": "FAIL", "expected": [{"x": 9, "y": 40, "value": 0}], "observed": [{"x": 9, "y": 40, "rgb": [255, 255, 255]}]}],
        "steps": [{"id": "one", "action": "screenshot", "status": "OK", "result": {"path": "one.png", "sha256": "a" * 64, "raw": {"path": "raw.bin", "sha256": "b" * 64}}}],
    }


def test_evidence_review_preserves_observed_pixels_and_advisory_failure(plan):
    _, spec, _ = plan
    hardware = report()
    context = evidence_context(spec, hardware)
    assert context["evidence"]["assertion-000"]["observed"][0]["rgb"] == [255, 255, 255]
    assert context["evidence"]["step-one"]["result"]["raw"]["sha256"] == "b" * 64
    assert context["evidence"]["report-summary"]["acceptance_verdict"] == "FAIL"
    approved = validate_evidence_review(response(EVIDENCE_CITATIONS), context)
    assert approved["decision"] == "APPROVE" and hardware["acceptance_verdict"] == "FAIL"
    assert validate_evidence_review(response(["assertion-000"], "REJECT"), context)["decision"] == "REJECT"


def test_missing_or_truncated_required_evidence_cannot_be_approved(plan):
    _, spec, _ = plan
    hardware = report(); hardware["acceptance"]["checks"] = []
    context = evidence_context(spec, hardware)
    with pytest.raises(ValueError): validate_evidence_review(response(EVIDENCE_CITATIONS), context)
    hardware = report(); hardware["cleanup"]["unbounded"] = "x" * 20000
    context = evidence_context(spec, hardware)
    assert context["evidence"]["cleanup"]["truncated"] is True
    with pytest.raises(ValueError, match="incomplete"): validate_evidence_review(response(EVIDENCE_CITATIONS), context)


def test_approval_cannot_ignore_truncated_observation_receipts(plan):
    _, spec, _ = plan
    hardware = report()
    hardware["steps"][0]["result"]["oversized"] = "x" * 20000
    context = evidence_context(spec, hardware)
    assert context["evidence"]["step-one"]["truncated"] is True
    with pytest.raises(ValueError, match="incomplete"):
        validate_evidence_review(response(EVIDENCE_CITATIONS), context)


def test_context_size_limit_fails_closed(plan):
    baseline, _, _ = plan
    baseline["name"] = "x" * 250000
    with pytest.raises(ValueError, match="byte limit"): author_context(baseline, "test", [])


@pytest.mark.parametrize("phase", ["contract_author", "contract_review", "evidence_review"])
def test_new_roles_use_separate_tool_disabled_codex_turns(tmp_path, plan, phase):
    _, spec, _ = plan
    item = {"rationale": "choose frozen bindings", "acceptance": spec["acceptance"]} if phase == "contract_author" else response(["policy"], "REJECT")
    program = f'''
        assert '--ephemeral' in args
        assert 'features.shell_tool=false' in args and 'features.multi_agent=false' in args
        prompt = sys.stdin.read()
        assert 'Do not call any tools.' in prompt
        start()
        finish(json.dumps({item!r}))
    '''
    backend = CodexProvider(fake_cli(tmp_path, program), model="gpt-6.1-sol")
    assert backend.complete(phase, {"test": "structured context"}, tmp_path / "turn", 4) == item
