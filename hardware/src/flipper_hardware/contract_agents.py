"""Bounded authoring and independent review interfaces for the supervisor.

Models select acceptance bindings from a trusted, frozen test plan. They never
supply device receipts, rewrite expected values, or determine hardware verdicts.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

from .controller_store import json_bytes
from .policy import CHECK_IDS, policy_catalog
from .runner import MAX_CASE_BYTES, _members, _text
from .verification import _parse_spec

MAX_CONTEXT_BYTES = 240 * 1024
MAX_ENTRY_BYTES = 12 * 1024
MAX_REVIEW_FINDINGS = 64
CONTRACT_CITATIONS = frozenset(("policy", "contract-readiness", "contract-responsiveness", "contract-exit"))
EVIDENCE_CITATIONS = frozenset(("report-summary", "cleanup", "connection")) | frozenset(
    "required-check-" + check for check in CHECK_IDS
)
INPUT_ID = re.compile(r"input-[0-9]{3}")


def _limited(value, limit=MAX_CONTEXT_BYTES):
    if len(json_bytes(value)) > limit:
        raise ValueError("agent context or response exceeds its byte limit")
    return value


def _entry(value):
    """Bound an optional receipt without concealing that content was omitted."""
    data = json_bytes(value)
    if len(data) > MAX_ENTRY_BYTES:
        return {"truncated": True, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return deepcopy(value)


def _inputs(inputs):
    if not isinstance(inputs, list) or len(inputs) > 8:
        raise ValueError("agent inputs must be a list of at most eight frozen text inputs")
    result = []
    seen = set()
    for item in inputs:
        _members(item, ("id", "name", "text", "sha256"), "frozen agent input")
        if not isinstance(item["id"], str) or not INPUT_ID.fullmatch(item["id"]) or item["id"] in seen:
            raise ValueError("agent input needs a unique input-NNN evidence ID")
        _text(item["name"], "input name", max_length=256)
        if not isinstance(item["text"], str) or "\0" in item["text"] or len(item["text"].encode("utf-8")) > 16 * 1024:
            raise ValueError("agent input text exceeds its limit or is invalid")
        if hashlib.sha256(item["text"].encode("utf-8")).hexdigest() != item["sha256"]:
            raise ValueError("agent input text differs from its frozen hash")
        seen.add(item["id"])
        result.append(deepcopy(item))
    if sum(len(item["text"].encode("utf-8")) for item in result) > 48 * 1024:
        raise ValueError("agent input texts exceed total byte limit")
    return result


def _objective(objective):
    _text(objective, "objective", max_length=4096)
    return objective


def _policy():
    return policy_catalog()["policies"][0]


def author_context(baseline, objective, inputs):
    """Show the frozen plan and source context, never an existing contract answer."""
    if not isinstance(baseline, dict) or type(baseline.get("version")) is not int or baseline["version"] != 1 or "acceptance" in baseline:
        raise ValueError("contract authoring requires a version-1 baseline without acceptance")
    selected = _inputs(inputs)
    return _limited({
        "phase": "contract_author", "objective": _objective(objective),
        "baseline": deepcopy(baseline), "inputs": selected, "policy": _policy(),
        "evidence": {"policy": _policy(), **{item["id"]: item for item in selected}},
        "constraints": "Select bindings and deadlines only; every baseline action, expected value, app identity and cleanup declaration is immutable.",
        "contract_rules": {
            "assertion_indices": "Zero-based indices into baseline.case.assertions.",
            "readiness_assertions": "Only indices whose assertion.step equals readiness.observation.",
            "responsiveness_assertions": "Only indices whose assertion.step equals responsiveness.after; never include a before-observation index. Matching before expectations are resolved automatically from the baseline.",
            "exit_assertions": "Only indices whose assertion.step equals exit.observation, asserting the exact idle loader output.",
            "validation_feedback": "Correct bindings or deadlines only. The frozen baseline, expected values, actions, app identity, cleanup and deterministic verdict rules remain immutable.",
        },
    })


def validate_authored_contract(response, baseline, base_path):
    """Accept only policy bindings; validation independently resolves the full spec."""
    _members(response, ("rationale", "acceptance"), "authored contract")
    _limited(response, 32 * 1024)
    _text(response["rationale"], "contract rationale", max_length=4096)
    if not isinstance(baseline, dict) or type(baseline.get("version")) is not int or baseline["version"] != 1 or "acceptance" in baseline:
        raise ValueError("contract authoring requires a version-1 baseline without acceptance")
    candidate = deepcopy(baseline)
    candidate["version"] = 2
    candidate["acceptance"] = deepcopy(response["acceptance"])
    raw = json_bytes(candidate)
    if len(raw) > MAX_CASE_BYTES:
        raise ValueError("authored specification exceeds its byte limit")
    validated, _, _ = _parse_spec(raw, Path(base_path))
    original = deepcopy(validated)
    original["version"] = 1
    del original["acceptance"]
    # Compare canonical JSON, which distinguishes true from 1 in nested values.
    if json.dumps(original, sort_keys=True) != json.dumps(baseline, sort_keys=True):
        raise ValueError("authored contract changed the frozen baseline")
    return validated


def review_context(spec, objective, inputs):
    """A separate reviewer gets the contract and source, not the author's rationale."""
    if not isinstance(spec, dict) or type(spec.get("version")) is not int or spec["version"] != 2:
        raise ValueError("contract review requires a version-2 specification")
    selected = _inputs(inputs)
    evidence = {"policy": _policy(), **{item["id"]: item for item in selected}}
    steps = {step["id"]: step for step in spec["case"]["steps"]}
    for role in ("readiness", "responsiveness", "exit"):
        part = spec["acceptance"]["contract"][role]
        bound = {key: steps[value] for key, value in part.items() if key not in ("assertions", "deadline_ms")}
        evidence["contract-" + role] = {
            "binding": deepcopy(part), "steps": deepcopy(bound),
            "assertions": [{"index": i, **deepcopy(spec["case"]["assertions"][i])} for i in part["assertions"]],
        }
    return _limited({
        "phase": "contract_review", "objective": _objective(objective),
        "spec": deepcopy(spec), "inputs": selected, "evidence": evidence,
        "approval_requires": sorted(CONTRACT_CITATIONS),
    })


def _validate_review(response, context, phase, required):
    _members(response, ("decision", "summary", "findings"), phase)
    _limited(response, 64 * 1024)
    if response["decision"] not in ("APPROVE", "REJECT"):
        raise ValueError("review decision must be APPROVE or REJECT")
    _text(response["summary"], "review summary", max_length=4096)
    findings = response["findings"]
    if not isinstance(findings, list) or not 1 <= len(findings) <= MAX_REVIEW_FINDINGS:
        raise ValueError("review must include one to 64 evidence-cited findings")
    if not isinstance(context, dict) or context.get("phase") != phase or not isinstance(context.get("evidence"), dict):
        raise ValueError("review context has the wrong phase or evidence mapping")
    evidence = context["evidence"]
    cited = set()
    for finding in findings:
        _members(finding, ("observation", "evidence"), "review finding")
        _text(finding["observation"], "review observation", max_length=2048)
        refs = finding["evidence"]
        if not isinstance(refs, list) or not 1 <= len(refs) <= 32 or any(not isinstance(ref, str) for ref in refs):
            raise ValueError("each review finding requires one to 32 evidence IDs")
        if len(set(refs)) != len(refs) or any(ref not in evidence for ref in refs):
            raise ValueError("review cites duplicate or unknown evidence IDs")
        cited.update(refs)
    if response["decision"] == "APPROVE":
        if not required <= cited:
            raise ValueError("approval does not cite every required review subject")
        if any(isinstance(item, dict) and item.get("truncated") for item in evidence.values()):
            raise ValueError("cannot approve incomplete evidence")
    return deepcopy(response)


def validate_contract_review(response, context):
    return _validate_review(response, context, "contract_review", CONTRACT_CITATIONS)


def evidence_context(spec, report):
    """Supply receipt observations and stable IDs, keeping review advisory."""
    if not isinstance(spec, dict) or spec.get("version") != 2 or not isinstance(report, dict):
        raise ValueError("evidence review requires a version-2 spec and report")
    evidence = {
        "report-summary": {key: deepcopy(report.get(key)) for key in ("status", "test_verdict", "acceptance_verdict", "phase", "started", "finished")},
        "device": _entry(report.get("device")),
        "cleanup": _entry({"cleanup": report.get("cleanup"), "errors": report.get("cleanup_errors")}),
        "connection": _entry({"connection": report.get("connection"),
            "events": [event for event in report.get("session_events", [])
                       if event.get("event") in ("claimed", "released")],
            "all_events_count": len(report.get("session_events", [])),
            "all_events_sha256": hashlib.sha256(json_bytes(report.get("session_events", []))).hexdigest()}),
        "acceptance-evidence": {"keys": sorted((report.get("acceptance_evidence") or {}).keys())},
        "install-input": _entry(report.get("install_input")),
    }
    receipts = report.get("acceptance_evidence") or {}
    for key in ("artifact", "final_health"):
        evidence["receipt-" + key] = _entry(receipts.get(key))
    for key, receipt in list((receipts.get("app_liveness") or {}).items())[:120]:
        evidence["liveness-" + key] = _entry(receipt)
    acceptance = report.get("acceptance") or {}
    evidence["required-acceptance"] = _entry(acceptance)
    for check in acceptance.get("checks", []):
        if check.get("id") in CHECK_IDS:
            key = "required-check-" + check["id"]
            if key in evidence:
                raise ValueError("report has duplicate required check receipts")
            evidence[key] = _entry(check)
    for index, item in enumerate(report.get("assertions", [])[:120]):
        evidence[f"assertion-{index:03d}"] = _entry({
            key: item[key] for key in ("step", "check", "expected", "observed", "status", "error") if key in item
        })
    for item in report.get("steps", [])[:120]:
        step_id = item.get("id")
        if not isinstance(step_id, str):
            raise ValueError("report step is missing an ID")
        key = "step-" + step_id
        if key in evidence:
            raise ValueError("report has duplicate step receipts")
        evidence[key] = _entry({name: item[name] for name in
            ("id", "action", "args", "status", "started", "finished", "result", "artifacts", "error") if name in item})
    return _limited({
        "phase": "evidence_review", "spec": deepcopy(spec), "evidence": evidence,
        "approval_requires": sorted(EVIDENCE_CITATIONS),
        "review_scope": "Evaluate recorded observations and evidence adequacy. The deterministic acceptance and test verdicts are authoritative; approval cannot promote a failure to PASS.",
    })


def validate_evidence_review(response, context):
    return _validate_review(response, context, "evidence_review", EVIDENCE_CITATIONS)
