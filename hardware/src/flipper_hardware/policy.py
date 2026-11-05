"""Versioned app acceptance policy, independent of model judgments.

interactive_app_v1 deliberately supports observable pixel or exact-file changes.
It does not infer responsiveness from successful transport acknowledgements.
"""
import hashlib

from .device import fap_metadata, require_pinned_profile
from .errors import HarnessError
from .runner import _integer, _members

POLICY = "interactive_app_v1"
CHECK_IDS = (
    "device_readiness", "artifact_compatibility", "installation_integrity",
    "launch_readiness", "responsiveness", "controlled_exit", "cleanup", "final_device_health",
)
EXPECTED_ARTIFACT = {"api_major": 88, "api_minor": 2, "hardware_target": 7}
IDLE = "No application is running"


def policy_catalog():
    """Machine-readable fixed policy discovery; these checks cannot be opted out."""
    return {"status": "OK", "policies": [{
        "id": POLICY, "specification_version": 2,
        "required_checks": list(CHECK_IDS),
        "contract_roles": ["readiness", "responsiveness", "exit"],
        "artifact_profile": dict(EXPECTED_ARTIFACT),
        "deadline_ms": {"minimum": 1, "maximum": 60000},
    }]}


def artifact_compatibility(data):
    """Conservative acceptance profile, stricter than the firmware's loader."""
    metadata = fap_metadata(data)
    if any(metadata[key] != value for key, value in EXPECTED_ARTIFACT.items()):
        raise HarnessError("artifact_incompatible", "Acceptance requires target 7 and FAP API 88.2",
                           details={"expected": EXPECTED_ARTIFACT, "observed": metadata})
    return {"status": "PASS", "metadata": metadata, "expected": dict(EXPECTED_ARTIFACT),
            "sha256": hashlib.sha256(data).hexdigest(),
            "md5": hashlib.md5(data, usedforsecurity=False).hexdigest()}


def _references(part, step_id, assertions):
    refs = part["assertions"]
    if not isinstance(refs, list) or not refs or len(refs) != len(set(map(str, refs))):
        raise ValueError("acceptance assertions must be nonempty unique indices")
    for index in refs:
        _integer(index, 0, len(assertions) - 1, "acceptance assertion index")
        if assertions[index]["step"] != step_id:
            raise ValueError("acceptance assertion must refer to its declared observation")


def _change_pairs(spec):
    contract = spec["acceptance"]["contract"]["responsiveness"]
    assertions = spec["case"]["assertions"]
    pairs = []
    for after_index in contract["assertions"]:
        after = assertions[after_index]
        for before_index, before in enumerate(assertions):
            if before["step"] != contract["before"] or before["check"] != after["check"]:
                continue
            if after["check"] == "pixels":
                first = {(p["x"], p["y"]): p["value"] for p in before["expected"]}
                changed = [(p["x"], p["y"]) for p in after["expected"]
                           if (p["x"], p["y"]) in first and first[p["x"], p["y"]] != p["value"]]
                if changed:
                    pairs.append((before_index, after_index, changed))
            elif after["check"] == "file_hex" and before["expected"].lower() != after["expected"].lower():
                pairs.append((before_index, after_index, None))
    return pairs


def validate_acceptance(spec):
    """Validate role bindings after the ordinary case/schema validator."""
    if spec.get("version") != 2:
        if "acceptance" in spec:
            raise ValueError("acceptance requires specification version 2")
        return
    acceptance = spec.get("acceptance")
    _members(acceptance, ("policy", "contract"), "acceptance")
    if acceptance["policy"] != POLICY:
        raise ValueError("unsupported required-check policy")
    contract = acceptance["contract"]
    _members(contract, ("readiness", "responsiveness", "exit"), "behavior contract")
    fields = {"readiness": ("launch", "observation", "assertions", "deadline_ms"),
              "responsiveness": ("before", "action", "after", "assertions", "deadline_ms"),
              "exit": ("action", "observation", "assertions", "deadline_ms")}
    steps = {step["id"]: step for step in spec["case"]["steps"]}
    order = {step["id"]: index for index, step in enumerate(spec["case"]["steps"])}
    assertions = spec["case"]["assertions"]
    for role, keys in fields.items():
        part = contract[role]
        _members(part, keys, f"contract {role}")
        _integer(part["deadline_ms"], 1, 60000, "contract deadline_ms")
        ids = [part[key] for key in keys if key not in ("assertions", "deadline_ms")]
        if any(not isinstance(value, str) or value not in steps for value in ids):
            raise ValueError("contract references an unknown step")
        positions = [order[value] for value in ids]
        if positions != sorted(set(positions)):
            raise ValueError("contract steps must be distinct and ordered")
        _references(part, part["after"] if role == "responsiveness" else part["observation"], assertions)
        minimum_wait = sum(step["args"]["seconds"] * 1000 for step in spec["case"]["steps"][positions[0]:positions[-1]+1]
                           if step["action"] in ("wait", "logs"))
        if minimum_wait > part["deadline_ms"]:
            raise ValueError("contract deadline is shorter than its declared waits")
    ready, response, exit_ = (contract[key] for key in ("readiness", "responsiveness", "exit"))
    if steps[ready["launch"]]["action"] != "launch":
        raise ValueError("readiness requires a launch step")
    for observation in (ready["observation"], response["before"], response["after"]):
        if steps[observation]["action"] not in ("screenshot", "read_fixture"):
            raise ValueError("app observations must be screenshots or fixture reads")
    if steps[response["before"]]["action"] != steps[response["after"]]["action"]:
        raise ValueError("responsiveness must compare the same observation type")
    if steps[response["before"]]["action"] == "read_fixture" and (
        steps[response["before"]]["args"]["remote_path"] != steps[response["after"]]["args"]["remote_path"]
    ):
        raise ValueError("responsiveness must observe the same fixture file")
    action = steps[response["action"]]
    if action["action"] != "press" or action["args"]["key"] == "back":
        raise ValueError("responsiveness requires a non-exit button action")
    if not (order[ready["observation"]] <= order[response["before"]] < order[exit_["action"]]
            and order[response["after"]] < order[exit_["action"]]):
        raise ValueError("required behaviors must follow readiness, response, then exit")
    for step in spec["case"]["steps"][order[ready["launch"]]+1:order[exit_["action"]]]:
        if step["action"] in ("launch", "close_app") or (step["action"] == "press" and step["args"]["key"] == "back"):
            raise ValueError("required lifecycle cannot cross an exit or relaunch")
        if step["action"] in ("write_new_fixture", "remove_fixture_file"):
            raise ValueError("required app observations cannot include harness fixture mutations")
    for step in spec["case"]["steps"][order[response["before"]]+1:order[response["after"]]]:
        if step["action"] == "press" and step["id"] != response["action"]:
            raise ValueError("responsiveness must isolate its declared input action")
    action = steps[exit_["action"]]
    if not (action["action"] == "close_app" or (action["action"] == "press" and action["args"]["key"] == "back")):
        raise ValueError("controlled exit requires Back or close_app")
    observed = steps[exit_["observation"]]
    if observed["action"] != "command" or observed["args"]["name"] not in ("loader_info", "loader info"):
        raise ValueError("exit observation must query loader state")
    if any(assertions[i]["check"] != "output_equals" or assertions[i]["expected"] != IDLE for i in exit_["assertions"]):
        raise ValueError("controlled exit requires an exact idle assertion")
    for role, observation in ((ready, ready["observation"]), (response, response["after"])):
        allowed = ("pixels", "counter_count", "screen_region_equals") if steps[observation]["action"] == "screenshot" else ("file_hex", "file_sha256", "file_size")
        if any(assertions[i]["check"] not in allowed for i in role["assertions"]):
            raise ValueError("app readiness/response must assert actual app observations")
    if not _change_pairs(spec):
        raise ValueError("responsiveness needs before/after pixel or exact-file assertions proving a change")


def pending_acceptance(spec=None, reason="Required evidence has not been collected"):
    if isinstance(spec, dict) and spec.get("version") != 2:
        return {"policy": None, "verdict": "NOT_REQUESTED", "checks": []}
    return {"policy": POLICY, "verdict": "INCOMPLETE", "checks": [
        {"id": key, "status": "NOT_RUN", "reason": reason, "evidence": []} for key in CHECK_IDS]}


def _stamp(step, key):
    value = step.get(key, {}).get("monotonic_ns")
    if type(value) is not int or value < 0:
        raise ValueError("missing monotonic operation timestamp")
    return value


def _observed_matches(item):
    """Reject contradictory assertion receipts instead of trusting a PASS label."""
    expected, observed, check = item.get("expected"), item.get("observed"), item.get("check")
    if check == "pixels":
        if not isinstance(observed, list):
            return False
        try:
            points = {(point["x"], point["y"]): list(point["rgb"]) for point in observed}
            return len(points) == len(observed) and all(points.get((p["x"], p["y"])) == [p["value"]] * 3 for p in expected)
        except (KeyError, TypeError):
            return False
    if check == "file_hex":
        return isinstance(observed, str) and observed.lower() == expected.lower()
    if check in ("file_sha256", "file_size", "output_equals"):
        return type(observed) is type(expected) and observed == expected
    if check == "screen_region_equals":
        return (isinstance(observed, dict) and bool(observed.get("sha256"))
                and observed.get("sha256") == observed.get("reference_sha256"))
    if check == "counter_count":
        if not isinstance(observed, dict):
            return False
        foreground, background = observed.get("foreground"), observed.get("background")
        return (foreground is not None and background is not None and foreground != background
                and observed.get("borders") == [foreground] * 8
                and observed.get("centers") == [foreground] * expected + [background] * (8 - expected))
    return False


def evaluate_acceptance(spec, report):
    """Derive acceptance exclusively from recorded deterministic receipts."""
    if not isinstance(spec, dict) or spec.get("version") != 2:
        return {"policy": None, "verdict": "NOT_REQUESTED", "checks": []}
    output = pending_acceptance(spec)
    checks = {item["id"]: item for item in output["checks"]}
    def record(key, status, reason, refs=()):
        checks[key].update(status=status, reason=reason, evidence=list(refs))
    try:
        validate_acceptance(spec)
    except (ValueError, TypeError, KeyError) as exc:
        output.update(verdict="ERROR", error={"code": "acceptance_contract", "message": str(exc)})
        return output
    evidence = report.get("acceptance_evidence", {})
    setup = report.get("setup", {})
    identity = report.get("device")
    artifact = evidence.get("artifact", {})
    expected_sha = report.get("install_input", {}).get("sha256")
    expected_name = report.get("install_input", {}).get("application")
    def valid_identity(value):
        if not isinstance(value, dict) or not value.get("hardware.uid") or value.get("hardware.target") != "7":
            return False
        try:
            require_pinned_profile(value)
        except (HarnessError, AttributeError, TypeError):
            return False
        return True
    if report.get("probe"):
        valid = (report["probe"].get("status") == "ok" and valid_identity(identity)
                 and report["probe"].get("identity") == identity
                 and setup.get("loader", {}).get("parsed", {}).get("application", "missing") is None
                 and setup.get("remote", {}).get("absent") is True
                 and all(item.get("absent") is True for item in setup.get("fixture_roots", [])))
        record("device_readiness", "PASS" if valid else "ERROR", "Device profile, idle loader and target absence verified" if valid else "Device readiness evidence is incomplete or invalid", ("probe", "setup"))
    if artifact:
        valid = (artifact.get("status") == "PASS" and artifact.get("sha256") == expected_sha
                 and all(artifact.get("metadata", {}).get(key) == value for key, value in EXPECTED_ARTIFACT.items()))
        record("artifact_compatibility", "PASS" if valid else "ERROR", "FAP matches the pinned target/API profile" if valid else "Invalid artifact compatibility receipt", ("acceptance_evidence.artifact",))
    elif report.get("error", {}).get("code") in ("artifact_incompatible", "invalid_fap"):
        record("artifact_compatibility", "FAIL", "FAP is incompatible or malformed", ("error",))
    install = setup.get("install")
    if install:
        valid = (install.get("status") == "ok" and install.get("verified") is True
                 and install.get("remote_path") == spec["app"]["remote"]
                 and install.get("sha256") == expected_sha and install.get("application") == expected_name
                 and install.get("remote_md5") == artifact.get("md5") and bool(artifact.get("md5")))
        record("installation_integrity", "PASS" if valid else "ERROR", "Installed bytes match the frozen artifact" if valid else "Installation integrity receipt is invalid", ("setup.install",))
    elif setup.get("install_error"):
        record("installation_integrity", "ERROR", "Installation failed", ("setup.install_error",))
    steps = {item.get("id"): item for item in report.get("steps", [])}
    case_assertions = spec["case"]["assertions"]
    def assertion(index):
        expected = case_assertions[index]
        found = [item for item in report.get("assertions", []) if all(item.get(key) == value for key, value in expected.items())]
        if len(found) != 1:
            return None
        return found[0]
    def live(step_id):
        item = evidence.get("app_liveness", {}).get(step_id, {})
        return item.get("status") == "OK" and item.get("application") == expected_name and item.get("sha256") == expected_sha and bool(expected_sha)
    contract = spec["acceptance"]["contract"]
    for role, key, start, finish, live_ids in (
        ("readiness", "launch_readiness", "launch", "observation", [contract["readiness"]["observation"]]),
        ("responsiveness", "responsiveness", "action", "after", [contract["responsiveness"]["before"], contract["responsiveness"]["after"]]),
        ("exit", "controlled_exit", "action", "observation", [contract["exit"]["action"]]),
    ):
        part = contract[role]
        ids = [part[start], part[finish]] + ([part["before"]] if role == "responsiveness" else [])
        records = [steps.get(item) for item in ids]
        refs = [f"steps.{item}" for item in ids] + [f"assertions.{index}" for index in part["assertions"]]
        if any(item is None or item.get("status") in ("SKIPPED", "STARTED") for item in records):
            continue
        if any(item.get("status") != "OK" for item in records):
            record(key, "ERROR", "A required operation failed", refs); continue
        selected = [assertion(index) for index in part["assertions"]]
        if any(item is None or item.get("status") == "SKIPPED" for item in selected):
            continue
        if any(item.get("status") != "PASS" for item in selected):
            record(key, "FAIL" if any(item.get("status") == "FAIL" for item in selected) else "ERROR", "A required assertion did not pass", refs); continue
        if any(not _observed_matches(item) for item in selected):
            record(key, "FAIL", "Recorded observation contradicts the required expectation", refs); continue
        try:
            elapsed = _stamp(steps[part[finish]], "finished") - _stamp(steps[part[start]], "started")
            if elapsed < 0:
                raise ValueError("nonmonotonic contract observation")
        except ValueError as exc:
            record(key, "ERROR", str(exc), refs); continue
        if elapsed > part["deadline_ms"] * 1_000_000:
            record(key, "FAIL", "Required response exceeded its deadline", refs); continue
        if not all(live(item) for item in live_ids):
            record(key, "ERROR", "Missing proof that the owned app was alive at the required boundary", refs); continue
        if role == "responsiveness":
            pairs = _change_pairs(spec)
            if not any(assertion(before) is not None and assertion(before).get("status") == "PASS" and _observed_matches(assertion(before)) for before, _, _ in pairs):
                record(key, "FAIL", "The required before-state assertion did not pass", refs); continue
        record(key, "PASS", "Required behavior and deadline verified", refs)
    cleanup = report.get("cleanup", {}).get("actions", [])
    if cleanup:
        required = [("uninstall", spec["app"]["remote"])]
        required += [("remove_file", path) for path in spec["cleanup"]["files"]]
        required += [("remove_directory", path) for path in spec["cleanup"]["directories"]]
        valid = not report.get("cleanup_errors") and all(
            any(item.get("action") == action and item.get("path") == path and item.get("status") == "OK" for item in cleanup)
            for action, path in required)
        valid = valid and any(item.get("action") == "uninstall" and item.get("result", {}).get("verified_absent") is True for item in cleanup)
        record("cleanup", "PASS" if valid else "ERROR", "Declared cleanup and app absence verified" if valid else "Cleanup is incomplete or failed", ("cleanup", "cleanup_errors"))
    health = evidence.get("final_health")
    if health:
        valid = (health.get("status") == "OK" and valid_identity(health.get("identity")) and valid_identity(identity)
                 and health["identity"]["hardware.uid"] == identity["hardware.uid"]
                 and health.get("loader", {}).get("status") == "ok"
                 and health["loader"].get("parsed", {}).get("application", "missing") is None
                 and report.get("connection", {}).get("after") == "released")
        record("final_device_health", "PASS" if valid else "ERROR", "Same device responds idle after cleanup and lease is released" if valid else "Final device health or lease release was not verified", ("acceptance_evidence.final_health", "connection"))
    statuses = [item["status"] for item in output["checks"]]
    output["verdict"] = ("ERROR" if "ERROR" in statuses or report.get("status") == "ERROR" else
                         "FAIL" if "FAIL" in statuses or report.get("test_verdict") == "FAIL" else
                         "PASS" if all(status == "PASS" for status in statuses) else "INCOMPLETE")
    return output
