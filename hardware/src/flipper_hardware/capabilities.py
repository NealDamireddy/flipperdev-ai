"""Versioned required-check policies bound to ordinary verification steps.

Declarations describe selected coverage, not automatically discovered app features.
Policies validate evidence structure; only execution can establish a result.
"""
from copy import deepcopy
import json
import re

from .runner import _integer, _members

REGISTRY = {
    "interactive.lifecycle": {
        "version": 1,
        "description": "Launch, observe an asserted screen, exit, and observe an idle loader.",
        "bindings": ["launch", "screen", "exit", "idle"],
    },
    "interactive.response": {
        "version": 1,
        "description": "One input produces an explicitly expected change at a sampled screen pixel.",
        "bindings": ["before", "input", "after"],
    },
    "settings.persistence": {
        "version": 1,
        "description": "Declared settings bytes match before and after an observed exit and relaunch.",
        "bindings": ["saved", "exit", "idle", "relaunch", "restored"],
    },
}


def catalog():
    from .capability_contract import POLICY_VERSION, PROFILES
    return {"status": "OK", "contract_version": 1, "capabilities": deepcopy(REGISTRY),
            "legacy_coverage": "DECLARED_OPTIONAL", "policy_version": POLICY_VERSION,
            "required_profiles": list(PROFILES)}


def _require(condition, message):
    if not condition:
        raise ValueError(f"capability contract: {message}")


def validate_contract(contract, case, cleanup):
    """Return resolved requirements, or reject the complete contract before USB/build."""
    if contract is None:
        return []
    if isinstance(contract, dict) and contract.get("version") == 2:
        from .capability_compile import compile_contract
        _members(contract, ("version", "policy_version", "contract_hash", "contract", "checks"), "capabilities")
        compiled = compile_contract(contract["contract"])
        _require(compiled["case"] == case, "compiled case was modified")
        _require(compiled["cleanup"] == cleanup, "compiled cleanup was modified")
        _require(compiled["capabilities"] == contract, "compiled policy or mandatory checks were modified")
        return [{"id": check["id"], "capability": check["id"], "version": 2,
                 "bindings": {str(i): step for i, step in enumerate(check["steps"])},
                 "assertion_indices": [i for i, assertion in enumerate(case["assertions"])
                                       if assertion["step"] in check["steps"]], "coverage": "REQUIRED"}
                for check in contract["checks"]]
    _members(contract, ("version", "checks"), "capabilities")
    _integer(contract["version"], 1, 1, "capability contract version")
    checks = contract["checks"]
    _require(isinstance(checks, list) and 1 <= len(checks) <= 32, "checks must contain 1–32 declarations")
    steps = {step["id"]: (i, step) for i, step in enumerate(case["steps"])}
    seen = set()
    resolved = []
    for declaration in checks:
        _members(declaration, ("id", "capability", "version", "bindings"), "capability check")
        name = declaration["capability"]
        ident = declaration["id"]
        _require(isinstance(ident, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ident), "invalid check id")
        _require(ident not in seen, "duplicate check id")
        seen.add(ident)
        _require(isinstance(name, str) and name in REGISTRY, "unknown capability")
        _integer(declaration["version"], 1, REGISTRY[name]["version"], "capability policy version")
        bindings = declaration["bindings"]
        roles = REGISTRY[name]["bindings"]
        _members(bindings, roles, "capability bindings")
        _require(all(isinstance(v, str) and v in steps for v in bindings.values()), "unknown step binding")
        positions = [steps[bindings[role]][0] for role in roles]
        _require(all(a < b for a, b in zip(positions, positions[1:])), "bound steps must occur in policy order")
        required = []

        def action(role, expected):
            step = steps[bindings[role]][1]
            _require(step["action"] == expected, f"{ident}.{role} must bind {expected}")
            return step

        def assertion(role, kind, predicate=lambda value: True):
            matches = [(i, check) for i, check in enumerate(case["assertions"])
                       if check["step"] == bindings[role] and check["check"] == kind and predicate(check["expected"])]
            _require(bool(matches), f"{ident}.{role} requires a {kind} assertion with a valid expectation")
            # Include every matching oracle, so conflicting extra expectations cannot be hidden.
            required.extend(i for i, _ in matches)
            return [check["expected"] for _, check in matches]

        def exit_idle():
            exit_step = steps[bindings["exit"]][1]
            _require(exit_step["action"] == "close_app" or
                     (exit_step["action"] == "press" and exit_step["args"]["key"] == "back"),
                     "exit must bind close_app or a Back input")
            idle = action("idle", "command")
            _require(idle["args"]["name"] in ("loader_info", "loader info"), "idle must inspect the loader")
            assertion("idle", "output_equals", lambda value: value == "No application is running")

        if name == "interactive.lifecycle":
            action("launch", "launch")
            action("screen", "screenshot")
            assertion("screen", "pixels", bool)
            exit_idle()
            _require(not any(s["action"] == "launch" for s in case["steps"][positions[0]+1:positions[-1]]),
                     "lifecycle may not include another launch")
        elif name == "interactive.response":
            action("before", "screenshot")
            action("input", "press")
            action("after", "screenshot")
            before = assertion("before", "pixels", bool)
            after = assertion("after", "pixels", bool)
            def pixels(groups):
                values = {}
                for group in groups:
                    for pixel in group:
                        point = (pixel["x"], pixel["y"])
                        _require(point not in values or values[point] == pixel["value"], "conflicting pixel expectations")
                        values[point] = pixel["value"]
                return values
            left, right = pixels(before), pixels(after)
            _require(any(left[p] != right[p] for p in left.keys() & right.keys()), "response requires an expected pixel change")
            _require(all(s["action"] == "wait" or s["id"] == bindings["input"]
                         for s in case["steps"][positions[0]+1:positions[-1]]),
                     "response may contain only its input and settling waits between observations")
        else:
            saved = action("saved", "read_fixture")
            restored = action("restored", "read_fixture")
            path = saved["args"]["remote_path"]
            _require(path == restored["args"]["remote_path"] and path in cleanup["files"],
                     "persistence must observe the same declared cleanup file")
            first = assertion("saved", "file_hex", bool)
            last = assertion("restored", "file_hex", bool)
            _require(len({v.lower() for v in first + last}) == 1, "saved and restored bytes must have the same expectation")
            exit_idle()
            action("relaunch", "launch")
            _require(all(s["action"] not in ("write_new_fixture", "remove_fixture_file", "launch")
                         or s["id"] == bindings["relaunch"]
                         for s in case["steps"][positions[0]+1:positions[-1]]),
                     "persistence may not rewrite fixtures or launch another session between observations")
        resolved.append({"id": ident, "capability": name, "version": declaration["version"],
                         "bindings": deepcopy(bindings), "assertion_indices": sorted(set(required))})
    return resolved


def summarize(contract, case, cleanup, report):
    """Derive coverage from original step/assertion receipts, never from model claims."""
    requirements = validate_contract(contract, case, cleanup)
    receipts = report.get("steps", [])
    steps = {step["id"]: step.get("status") for step in receipts}
    duplicate_steps = len(steps) != len(receipts)
    expected_steps = {step["id"]: step for step in case["steps"]}
    invalid_receipts = {step["id"] for step in receipts
                        if step["id"] not in expected_steps or any(
                            step.get(field) != expected_steps[step["id"]][field] for field in ("action", "args"))}
    def key(check):
        return json.dumps({k: check[k] for k in ("step", "check", "expected")}, sort_keys=True)
    observed = {}
    for check in report.get("assertions", []):
        observed.setdefault(key(check), []).append(check.get("status"))
    output = []
    for requirement in requirements:
        statuses = [steps.get(step, "SKIPPED") for step in requirement["bindings"].values()]
        for index in requirement["assertion_indices"]:
            statuses.extend(observed.get(key(case["assertions"][index]), ["SKIPPED"]))
        status = ("ERROR" if "ERROR" in statuses else "FAIL" if "FAIL" in statuses else
                  "PASS" if all(s in ("OK", "PASS") for s in statuses) else "NOT_RUN")
        if invalid_receipts.intersection(requirement["bindings"].values()):
            status = "ERROR"
        if duplicate_steps or any(len(observed.get(key(case["assertions"][i]), [])) != 1
                                  for i in requirement["assertion_indices"]):
            status = "ERROR" if duplicate_steps else "NOT_RUN"
        navigation = any(step.get("error", {}).get("code") == "navigation_precondition"
                         for step in receipts if step["id"] in requirement["bindings"].values())
        behavior = "INCONCLUSIVE" if navigation else status if status in ("PASS", "FAIL") else "NOT_RUN"
        output.append({**requirement, "status": status, "behavior": behavior,
                       "execution": "ERROR" if "ERROR" in statuses else "COMPLETED" if status in ("PASS", "FAIL") else "NOT_RUN",
                       "coverage": requirement.get("coverage", "DECLARED_OPTIONAL"),
                       "reason": "navigation_precondition" if navigation else None})
    return output


def summary(contract, checks, report):
    """Separate behavior, execution, coverage and teardown; fail closed on incomplete checks."""
    required = bool(contract and contract.get("version") == 2)
    cleanup = "ERROR" if report.get("cleanup_errors") else "CLEAN" if report.get("connection", {}).get("after") == "released" else "NOT_RUN"
    behavior = ("FAIL" if any(c["behavior"] == "FAIL" for c in checks) else
                "INCONCLUSIVE" if any(c["behavior"] == "INCONCLUSIVE" for c in checks) else
                "PASS" if checks and all(c["behavior"] == "PASS" for c in checks) else "NOT_RUN")
    execution = "INTERRUPTED" if report.get("error", {}).get("code") == "cancelled" else "ERROR" if report.get("error") else "COMPLETED" if report.get("test_verdict") in ("PASS", "FAIL") else "NOT_RUN"
    return {"execution": execution, "behavior": behavior, "cleanup": cleanup,
            "coverage": "REQUIRED" if required else "DECLARED_OPTIONAL",
            "required_check_ids": [c["id"] for c in checks] if required else [],
            "complete": required and behavior == "PASS" and cleanup == "CLEAN" and execution == "COMPLETED"}


def bind_artifact(spec, app):
    """Freeze an already validated specification to its verified artifact, preserving policy."""
    spec["app"] = deepcopy(app)
    if spec.get("capabilities", {}).get("version") == 2:
        from .capability_compile import compile_contract
        contract = deepcopy(spec["capabilities"]["contract"])
        contract["app"] = deepcopy(app)
        compiled = compile_contract(contract)
        spec["capabilities"] = compiled["capabilities"]
    return spec
