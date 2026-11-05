"""Reconcile an interrupted verification under a fresh device lease."""

import hashlib
from copy import deepcopy
from pathlib import Path

from .device import MAX_FAP_BYTES, Device
from .errors import HarnessError
from .rpc import STORAGE_NOT_EXIST
from .runner import EVIDENCE_RESERVATION, _artifacts, _number, file_record, prepare_evidence, stamp
from .verification import (
    _CaseDevice, _Journal, _checkpoint, _check_root_absent, _checked, _cleanup_action,
    _delete_directory, _delete_file, _device_uid, _error, _loader, _parse_spec, _read_spec,
    _stat, _uninstall,
)


def _absence_proven(proof, path):
    return (isinstance(proof, dict) and proof.get("path") == path
            and proof.get("absent") is True and "entry" in proof and proof["entry"] is None
            and proof.get("rpc_status") == STORAGE_NOT_EXIST)


def _load_original(path, original, report):
    raw = _read_spec(path)
    if hashlib.sha256(raw).hexdigest() != original.get("spec", {}).get("sha256"):
        raise HarnessError("recovery_spec_mismatch", "Frozen specification differs from the interrupted attempt")
    spec, _, fap = _parse_spec(raw, path.parent)
    if fap is None:
        raise HarnessError("recovery_artifact_missing", "Recovery requires a frozen artifact specification")
    remote = spec["app"]["remote"]
    expected_intent = {"path": remote, "sha256": fap[2]}
    expected_artifact = {"sha256": fap[2], "size": len(fap[0]), "application": fap[1]}
    setup = original.get("setup", {})
    original_artifact = original.get("install_input", {})
    if setup.get("install_intent") != expected_intent or any(
        original_artifact.get(key) != value for key, value in expected_artifact.items()
    ):
        raise HarnessError("recovery_artifact_mismatch", "Frozen FAP differs from the original install intent")
    roots = setup.get("fixture_roots", [])
    if (not _absence_proven(setup.get("remote"), remote)
            or len(roots) != len(spec["fixture_roots"])
            or any(not _absence_proven(proof, root) for root, proof in zip(spec["fixture_roots"], roots))):
        raise HarnessError("recovery_absence_unproven", "Original absence of the app and fixture roots is required")
    uid = _device_uid(original.get("device"))
    report["expected"] = {"hardware_uid": uid, "remote": remote, "fixture_roots": spec["fixture_roots"],
                          **expected_artifact}
    return spec, fap, uid


def _read_remote(device, remote, fap, original, current, report):
    state = report["remote"] = _stat(device, remote)
    if state["absent"]:
        return None
    kind, size = state["entry"]
    if kind != "file" or not 0 < size <= MAX_FAP_BYTES:
        raise HarnessError("recovery_remote_unverified", "Remote app is empty or is not a bounded file")
    data = device._enter_rpc().download(remote, MAX_FAP_BYTES)
    observed = hashlib.sha256(data).hexdigest()
    state.update(observed_sha256=observed, observed_bytes=len(data))
    if len(data) == size and observed == fap[2]:
        state["match"] = "full"
        return observed
    setup = original["setup"]
    if (len(data) == size < len(fap[0]) and fap[0].startswith(data) and current is None
            and not setup.get("launch_intents") and not setup.get("install")
            and not any(step.get("action") == "launch" and step.get("status") != "SKIPPED"
                        for step in original.get("steps", []))):
        state["match"] = "prefix"
        return observed
    raise HarnessError("recovery_remote_mismatch", "Remote app differs from the interrupted install")


def _back_remaining(spec, original, report, attempt_back_intents, recovery_back_intents):
    original_actions = [event for action in original.get("cleanup", {}).get("actions", [])
                        if action.get("action") == "close_app" for event in action["back_events"]]
    recovered = len(report["recovery_back_actions"])
    if len(original_actions) < (attempt_back_intents or 0) or recovered < (recovery_back_intents or 0):
        raise HarnessError("recovery_history_missing", "Checkpoint omits a recorded Back intent")
    used = len(original_actions) + recovered
    limit = spec["cleanup"]["back_presses"]
    report["back_budget"] = {"limit": limit, "original_intents": len(original_actions),
                             "prior_recovery_intents": recovered}
    if used > limit:
        raise HarnessError("recovery_back_budget", "Recorded Back actions exceed the original cleanup budget")
    return limit - used


def _reconcile(device, spec, fap, original, report, journal, remaining):
    remote = spec["app"]["remote"]
    cleanup = spec["cleanup"]
    report["loader"], current = _loader(device)
    observed = _read_remote(device, remote, fap, original, current, report)
    launches = original["setup"].get("launch_intents", [])
    if current is not None:
        last_launch = launches[-1] if launches else {}
        if (current != fap[1] or observed != fap[2]
                or last_launch.get("remote") != remote or last_launch.get("application") != fap[1]
                or last_launch.get("sha256") != fap[2]
                or last_launch.get("status") not in ("STARTED", "OK", "ACKNOWLEDGED")
                or last_launch.get("closed") or report.get("owned_app_closed")):
            raise HarnessError("recovery_app_ownership", "Running app cannot be attributed to the interrupted attempt",
                               details={"application": current})
        case_device = _CaseDevice(device, remote, fap, remaining, report, journal,
                                  recovery_back_actions=report["recovery_back_actions"])
        case_device.launched = True
        case_device.close_app()
    elif launches and not report.get("owned_app_closed"):
        report["owned_app_closed"] = True
        journal("recovery_loader_idle", report)

    case_started = any(step.get("status") != "SKIPPED" for step in original.get("steps", []))
    if case_started:
        for path in cleanup["files"]:
            _cleanup_action(report, "remove_file", path, lambda record: _delete_file(device, path, record),
                            journal=journal)
        for path in sorted(cleanup["directories"], key=lambda path: -path.count("/")):
            _cleanup_action(report, "remove_directory", path, lambda record: _delete_directory(device, path, record),
                            journal=journal)
    for root in spec["fixture_roots"]:
        _cleanup_action(report, "check_fixture_root", root, lambda record: _check_root_absent(device, root, record))
    if observed is not None:
        _cleanup_action(report, "uninstall", remote, lambda record: _uninstall(device, remote, observed, record),
                        journal=journal)
    _cleanup_action(report, "check_app_absent", remote, lambda record: _check_root_absent(device, remote, record))


def recover_attempt(spec_path, checkpoint_report, evidence_dir, *, port=None, timeout=5,
                    device_factory=None, observer=None, mutation_authorized=None,
                    attempt_back_intents=None, recovery_back_intents=None):
    """Reconcile only paths proven absent before the interrupted install.

    Pass the latest recovery checkpoint on retry to retain prior Back intents.
    A durable store can supply independent install-authorization and Back-event
    counts when checking the integrity of the latest checkpoint.
    """
    directory = prepare_evidence(evidence_dir)
    journal = _Journal(directory, observer if observer is not None else lambda event, report: None)
    checkpoint = deepcopy(checkpoint_report)
    original = checkpoint.get("original_checkpoint", checkpoint)
    report = {
        "status": "ERROR", "recovery_verdict": "NEEDS_OPERATOR", "test_verdict": "NOT_RUN",
        "started": stamp(), "phase": "preflight", "original_checkpoint": original,
        "recovery_back_actions": checkpoint.get("recovery_back_actions", []),
        "owned_app_closed": checkpoint.get("owned_app_closed", False),
        "cleanup": {"actions": []}, "cleanup_errors": [], "device": None,
        "connection": {"before": "unclaimed", "after": "unclaimed"},
    }
    session = None
    try:
        _number(timeout, 0.1, 60, "timeout")
        if "original_checkpoint" in checkpoint and not isinstance(checkpoint.get("recovery_back_actions"), list):
            raise HarnessError("recovery_history_missing", "Recovery continuation requires its recorded Back history")
        setup = original.get("setup", {})
        if mutation_authorized is False or "install_intent" not in setup:
            if (mutation_authorized is True or attempt_back_intents or recovery_back_intents
                    or setup.get("install") is not None
                    or setup.get("install_error") or setup.get("launch_intents")
                    or any(step.get("status") != "SKIPPED" for step in original.get("steps", []))
                    or original.get("cleanup", {}).get("actions") or report["recovery_back_actions"]):
                raise HarnessError("recovery_intent_missing", "Mutation evidence is missing its original install intent")
            report["reason"] = "no_durable_install_intent"
            journal("recovery_no_mutation", report)
            return report
        spec, fap, expected_uid = _load_original(Path(spec_path).resolve(), original, report)
        remaining = _back_remaining(spec, original, report, attempt_back_intents, recovery_back_intents)
        session = (device_factory or Device)(port, directory, timeout=timeout, fixture_roots=spec["fixture_roots"])
        with session as device:
            report["connection"]["after"] = "claimed"
            report["probe"] = _checked(device.probe())
            report["device"] = report["probe"].get("identity")
            actual_uid = _device_uid(report["device"])
            if actual_uid != expected_uid:
                raise HarnessError("recovery_device_mismatch", "Recovery device differs from original hardware.uid",
                                   details={"expected_uid": expected_uid, "observed_uid": actual_uid})
            report["phase"] = "reconcile"
            journal("recovery_identity_proven", report)
            _reconcile(device, spec, fap, original, report, journal, remaining)
    except (Exception, KeyboardInterrupt) as exc:
        report["error"] = _error(exc)
    finally:
        if session is not None:
            report["session_events"] = list(getattr(session, "session_events", ()))
            errors = list(getattr(session, "cleanup_errors", ()))
            report["cleanup_errors"].extend(errors)
            if report["connection"]["after"] == "claimed":
                report["connection"]["after"] = "cleanup_error" if errors else "released"
        if not report["cleanup_errors"] and "error" not in report:
            report.update(status="OK", recovery_verdict="CLEAN")
        report.update(phase="finished", finished=stamp())
        report["artifacts"] = [file_record(item, directory) for item in sorted(_artifacts(directory))
                               if item != directory / "report.json"]
        _checkpoint(directory, report)
        (directory / EVIDENCE_RESERVATION).rmdir()
    return report
