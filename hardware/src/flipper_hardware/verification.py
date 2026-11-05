"""Standalone build, install, test and teardown under a single device lease."""

import hashlib
import json
import os
import re
from copy import deepcopy
from pathlib import Path
from time import monotonic, sleep

from .build import build_app
from .capabilities import validate_contract, summarize as summarize_capabilities, summary as capability_summary
from .device import FIXTURE_ROOT, MAX_FAP_BYTES, Device, _fap_name, _fixture_path, require_pinned_profile
from .errors import HarnessError
from .policy import validate_acceptance, artifact_compatibility, evaluate_acceptance, pending_acceptance
from .runner import (
    EVIDENCE_RESERVATION, MAX_CASE_BYTES, _app_path, _artifacts, _integer, _invalid_constant, _members,
    _number, _parse_case, _strict_object, _text, error_record, execute_steps,
    file_record, prepare_evidence, require_ok, stamp, write_json,
)


def _relative(value, base, label):
    _text(value, label, max_length=4096)
    if Path(value).is_absolute():
        raise ValueError(f"{label} must be relative to the specification")
    return (base / value).resolve()


def _read_fap(path):
    if path.suffix != ".fap" or not path.is_file():
        raise ValueError("app artifact must be a regular .fap file")
    with path.open("rb") as stream:
        data = stream.read(MAX_FAP_BYTES + 1)
    if len(data) > MAX_FAP_BYTES:
        raise ValueError("FAP exceeds the 8 MiB size limit")
    return data, _fap_name(data), hashlib.sha256(data).hexdigest()


def _path_list(values, label):
    if not isinstance(values, list) or len(values) > 128 or any(not isinstance(v, str) for v in values):
        raise ValueError(f"{label} must be a list of at most 128 paths")
    if len({path.lower() for path in values}) != len(values):
        raise ValueError(f"{label} contains duplicate paths")
    return values


def _parse_spec(raw, base):
    spec = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object, parse_constant=_invalid_constant)
    if not isinstance(spec, dict):
        raise ValueError("specification must be an object")
    _integer(spec.get("version"), 1, 2, "specification version")
    _members(spec, ("version", "name", "app", "fixture_roots", "cleanup", "case") +
             (("capabilities",) if "capabilities" in spec else ()) +
             (("acceptance",) if spec["version"] == 2 else ()), "specification")
    _text(spec["name"], "specification name", max_length=128)
    app = spec["app"]
    if not isinstance(app, dict):
        raise ValueError("app must be an object")
    artifact = "artifact" in app
    _members(app, ("artifact", "sha256", "remote") if artifact else ("project", "remote"), "app")
    _app_path(app["remote"])
    local = _relative(app["artifact" if artifact else "project"], base, "app path")
    roots = _path_list(spec["fixture_roots"], "fixture_roots")
    if any(not FIXTURE_ROOT.fullmatch(root) for root in roots):
        raise ValueError("fixture_roots must be canonical /ext/apps_data/hw_verify_ paths")

    cleanup = spec["cleanup"]
    _members(cleanup, ("files", "directories", "back_presses"), "cleanup")
    _integer(cleanup["back_presses"], 0, 4, "cleanup.back_presses")
    files = _path_list(cleanup["files"], "cleanup.files")
    directories = _path_list(cleanup["directories"], "cleanup.directories")
    for path in files + directories:
        _fixture_path(path, frozenset(roots))
    if not set(roots).issubset(directories):
        raise ValueError("cleanup.directories must declare every fixture root")
    for path in files + directories:
        if path not in roots and path.rsplit("/", 1)[0] not in directories:
            raise ValueError(f"cleanup.directories must declare the parent of {path}")
    all_paths = {path.lower() for path in files + directories}
    directory_aliases = {item.lower() for item in directories}
    for path in files:
        lower = path.lower()
        if (path in roots or lower in directory_aliases
                or any(other.startswith(lower + "/") for other in all_paths)):
            raise ValueError(f"conflicting cleanup file: {path}")

    # Reject forbidden installs before the shared validator could inspect their local paths.
    case = spec["case"]
    steps = case.get("steps") if isinstance(case, dict) else None
    if isinstance(steps, list) and any(isinstance(step, dict) and step.get("action") == "install" for step in steps):
        raise ValueError("verification cases cannot install apps")
    case = _parse_case(json.dumps(case, allow_nan=False).encode("utf-8"), base, fixture_roots=roots)
    for step in case["steps"]:
        if step["action"] == "launch" and step["args"]["remote"] != app["remote"]:
            raise ValueError("verification cases may launch only the specified app")
        if step["action"] in ("write_new_fixture", "remove_fixture_file") and step["args"]["remote_path"] not in files:
            raise ValueError("fixture mutation targets must be declared in cleanup.files")
    spec["case"] = case
    if "capabilities" in spec:
        if spec["capabilities"] is None:
            raise ValueError("capabilities must be an object")
        validate_contract(spec["capabilities"], case, cleanup)
        if spec["capabilities"]["version"] == 2:
            from .capability_compile import compile_contract
            compiled = compile_contract(spec["capabilities"]["contract"])
            if compiled["app"] != app or compiled["fixture_roots"] != spec["fixture_roots"]:
                raise ValueError("compiled app or fixture scope was modified")

    validate_acceptance(spec)
    fap = None
    if artifact:
        if not isinstance(app["sha256"], str) or not re.fullmatch(r"[0-9a-fA-F]{64}", app["sha256"]):
            raise ValueError("app.sha256 must be a SHA-256 hex digest")
        fap = _read_fap(local)
        if fap[2] != app["sha256"].lower():
            raise HarnessError("artifact_hash_mismatch", "Supplied FAP differs from app.sha256")
        if spec["version"] == 2:
            artifact_compatibility(fap[0])
    elif not local.is_dir() or not (local / "application.fam").is_file() or (local / "application.fam").is_symlink():
        raise ValueError("app project must be a directory containing a regular application.fam")
    return spec, local, fap


def _read_spec(path):
    if not path.is_file():
        raise ValueError("specification path must be a regular file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_CASE_BYTES + 1)
    if len(raw) > MAX_CASE_BYTES:
        raise ValueError("specification is larger than 1 MB")
    return raw


def validate_spec(spec_path):
    """Validate the specification and its local inputs without build or device access."""
    path = Path(spec_path).resolve()
    spec, _, _ = _parse_spec(_read_spec(path), path.parent)
    return {"status": "OK", "name": spec["name"], "app": spec["app"],
            "fixture_roots": spec["fixture_roots"], "steps": len(spec["case"]["steps"]),
            "assertions": len(spec["case"]["assertions"]),
            "acceptance": pending_acceptance(spec),
            "capabilities": validate_contract(spec.get("capabilities"), spec["case"], spec["cleanup"])}


def _checkpoint(directory, report):
    temp = directory / ".report.tmp"
    write_json(temp, report)
    os.replace(temp, directory / "report.json")


class _Journal:
    def __init__(self, directory, observer):
        self.directory = directory
        self.observer = observer
        self.failure = None

    def __call__(self, event, report):
        if self.failure is not None:
            raise self.failure
        if self.observer is None:
            return
        try:
            _checkpoint(self.directory, report)
            self.observer(event, deepcopy(report))
        except (Exception, KeyboardInterrupt) as exc:
            self.failure = HarnessError("journal_failed", f"Could not persist {event}",
                                        details={"cause": _error(exc)})
            raise self.failure from exc


def _device_uid(identity):
    uid = identity.get("hardware.uid") if isinstance(identity, dict) else None
    if not isinstance(uid, str) or not uid.strip():
        raise HarnessError("device_identity", "Durable hardware operations require hardware.uid")
    require_pinned_profile(identity)
    return uid


def _checked(result):
    require_ok(result)
    return result


def _loader(device):
    result = _checked(device.command("loader info"))
    name = result["parsed"]["application"]
    if name is not None and (not isinstance(name, str) or not name):
        raise HarnessError("loader_state", "Missing or invalid loader application state")
    return result, name


def _stat(device, path):
    client = device._enter_rpc()
    entry = client.storage_stat(path)
    reply = client.last_reply
    return {"path": path, "entry": list(entry) if entry is not None else None, "absent": entry is None,
            "command_id": reply.command_id, "rpc_status": reply.status}


def _require_idle(device, record):
    record["loader"], name = _loader(device)
    if name is not None:
        raise HarnessError("app_busy", "Verification operation requires an idle loader", details={"application": name})


def _assert_current_app_file(device, path, expected_sha):
    client = device._enter_rpc()
    entry = client.storage_stat(path)
    if entry is None or entry[0] != "file" or not 0 < entry[1] <= MAX_FAP_BYTES:
        raise HarnessError("app_ownership", "Installed app is missing or is not a bounded file")
    data = client.download(path, MAX_FAP_BYTES)
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != entry[1] or digest != expected_sha:
        raise HarnessError("app_ownership", "Installed app no longer matches the verification input",
                           details={"expected_sha256": expected_sha, "observed_sha256": digest})
    return digest


class _CaseDevice:
    def __init__(self, device, remote, fap, back_presses, report, journal, *, recovery_back_actions=None):
        self.device = device
        self.remote = remote
        self.name = fap[1]
        self.sha = fap[2]
        self.md5 = hashlib.md5(fap[0], usedforsecurity=False).hexdigest()
        self.back_remaining = back_presses
        self.report = report
        self.journal = journal
        self.recovery_back_actions = recovery_back_actions
        self.launched = False
        self.acceptance_contract = None

    def __getattr__(self, name):
        return getattr(self.device, name)

    def guard_observation(self):
        _, current = _loader(self.device)
        if not self.launched or current != self.name:
            raise HarnessError("app_ownership", "Observation requires the current app to match an owned launch")
        _assert_current_app_file(self.device, self.remote, self.sha)
        _, current = _loader(self.device)
        if current != self.name:
            raise HarnessError("app_ownership", "Loader changed during observation")

    def _record_liveness(self, step_id):
        record = {"status": "STARTED", "at": stamp()}
        self.report["acceptance_evidence"].setdefault("app_liveness", {})[step_id] = record
        try:
            loader, current = _loader(self.device)
            record.update(loader=loader, application=current)
            if not self.launched or current != self.name:
                raise HarnessError("app_not_live", "Required behavior observation needs the owned app running")
            record["sha256"] = _assert_current_app_file(self.device, self.remote, self.sha)
            # The hash read takes a separate RPC session; check the loader again.
            record["loader_after"], current = _loader(self.device)
            if current != self.name:
                raise HarnessError("app_not_live", "Owned app exited during the liveness check")
            record["status"] = "OK"
        except (Exception, KeyboardInterrupt) as exc:
            record.update(status="ERROR", error=_error(exc))
            raise

    def before_step(self, step, entry):
        if self.acceptance_contract and step["id"] == self.acceptance_contract["exit"]["action"]:
            self._record_liveness(step["id"])

    def after_step(self, step, entry):
        contract = self.acceptance_contract
        if contract and step["id"] in {contract["readiness"]["observation"],
                                     contract["responsiveness"]["before"],
                                     contract["responsiveness"]["after"]}:
            self._record_liveness(step["id"])

    def press(self, key, kind):
        _, current = _loader(self.device)
        if not self.launched or current != self.name:
            raise HarnessError("app_ownership", "Key input requires the current app to match an owned launch")
        _assert_current_app_file(self.device, self.remote, self.sha)
        _, current = _loader(self.device)
        if current != self.name:
            raise HarnessError("app_ownership", "Loader changed before key input")
        return self.device.press(key, kind)

    def write_new_fixture(self, remote_path, data):
        _require_idle(self.device, {})
        return self.device.write_new_fixture(remote_path, data)

    def remove_fixture_file(self, remote_path, expected_sha256):
        _require_idle(self.device, {})
        return self.device.remove_fixture_file(remote_path, expected_sha256)

    def launch(self, remote):
        if remote != self.remote:
            raise HarnessError("app_ownership", "Launch target differs from installed app")
        _assert_current_app_file(self.device, self.remote, self.sha)
        _require_idle(self.device, {})
        self.launched = False
        intent = {"status": "STARTED", "remote": remote, "application": self.name, "sha256": self.sha}
        if self.journal.observer is not None:
            self.report["setup"].setdefault("launch_intents", []).append(intent)
            self.journal("launch_started", self.report)
        result = None
        try:
            result = _checked(self.device.launch(remote))
            if (result.get("remote_path") != self.remote or result.get("application") != self.name
                    or result.get("installed_this_session") is not True or result.get("remote_md5") != self.md5):
                raise HarnessError("app_ownership", "Launch receipt does not match the verified installation")
            self.launched = True
            intent.update(status="OK", receipt=result)
            return result
        except (Exception, KeyboardInterrupt) as exc:
            intent.update(status="ERROR", error=_error(exc))
            # Device records ownership immediately after a successful APP_START reply.
            # A subsequent loader read can fail before launch returns its receipt.
            if (result is None and isinstance(self.device, Device) and self.device._owned_app == remote
                    and self.device._owned_name == self.name):
                self.launched = True
                self.report["setup"]["launch_ack_without_receipt"] = {"remote": remote, "application": self.name}
                intent["status"] = "ACKNOWLEDGED"
            raise
        finally:
            self.journal("launch_finished", self.report)

    def _settle_after_back(self):
        # The input RPC acknowledges delivery before the app can finish exiting.
        deadline = monotonic() + (0.25 if self.back_remaining else 1)
        while True:
            result, current = _loader(self.device)
            remaining = deadline - monotonic()
            if current != self.name or remaining <= 0:
                return result, current
            sleep(min(0.05, remaining))

    def close_app(self):
        record = {"action": "close_app", "back_events": []}
        self.report["cleanup"]["actions"].append(record)
        try:
            record["loader_before"], current = _loader(self.device)
            while current is not None:
                if not self.launched or current != self.name:
                    raise HarnessError("app_ownership", "Current app does not match an owned launch",
                                       details={"observed": current, "expected": self.name})
                if not self.back_remaining:
                    raise HarnessError("app_close_failed", "Owned app did not return to idle within the Back budget")
                record["verified_sha256"] = _assert_current_app_file(self.device, self.remote, self.sha)
                record["loader_before_back"], current = _loader(self.device)
                if current is None:
                    break
                if current != self.name:
                    raise HarnessError("app_ownership", "Loader changed during close")
                self.back_remaining -= 1
                event = {"status": "STARTED"}
                record["back_events"].append(event)
                if self.recovery_back_actions is not None:
                    self.recovery_back_actions.append(event)
                self.journal("cleanup_back_started", self.report)
                try:
                    event["result"] = _checked(self.device.press("back"))
                    event["status"] = "OK"
                except (Exception, KeyboardInterrupt) as exc:
                    event.update(status="ERROR", error=_error(exc))
                    raise
                finally:
                    self.journal("cleanup_back_finished", self.report)
                event["loader_after"], current = self._settle_after_back()
            self.launched = False
            record["status"] = "OK"
            if self.recovery_back_actions is not None:
                self.report["owned_app_closed"] = True
            else:
                intents = self.report["setup"].get("launch_intents", [])
                if intents:
                    intents[-1]["closed"] = True
            self.journal("cleanup_close_finished", self.report)
            return {"status": "ok", "closed": bool(record["back_events"]), "loader": record}
        except (Exception, KeyboardInterrupt) as exc:
            record.update(status="ERROR", error=_error(exc))
            raise


def _error(exc):
    if isinstance(exc, KeyboardInterrupt):
        return {"code": "cancelled", "message": "verification interrupted"}
    return error_record(exc)


def _cleanup_action(report, action, path, operation, *, journal=None):
    record = {"action": action, "path": path}
    report["cleanup"]["actions"].append(record)
    if journal is not None:
        record["status"] = "STARTED"
        journal(f"cleanup_{action}_started", report)
    try:
        operation(record)
        record["status"] = "OK"
    except (Exception, KeyboardInterrupt) as exc:
        record.update(status="ERROR", error=_error(exc))
        report["cleanup_errors"].append({"action": action, "path": path, **record["error"]})
    finally:
        if journal is not None:
            journal(f"cleanup_{action}_finished", report)


def _delete_file(device, path, record):
    _require_idle(device, record)
    record["stat"] = _stat(device, path)
    if record["stat"]["absent"]:
        return
    record["observed"] = observed = _checked(device.read_fixture(path))
    if observed.get("remote_path") != path:
        raise HarnessError("fixture_ownership", "Fixture read did not identify the declared file")
    record["result"] = result = _checked(device.remove_fixture_file(path, observed["sha256"]))
    if result.get("verified") is not True:
        raise HarnessError("fixture_remove_unverified", "Fixture removal was not verified")


def _delete_directory(device, path, record):
    _require_idle(device, record)
    record["result"] = result = _checked(device.remove_fixture_directory(path))
    if result.get("verified_absent") is not True:
        raise HarnessError("fixture_remove_unverified", "Fixture directory absence was not verified")


def _uninstall(device, path, sha, record):
    _require_idle(device, record)
    record["result"] = result = _checked(device.uninstall(path, sha))
    if result.get("verified_absent") is not True:
        raise HarnessError("uninstall_unverified", "FAP absence was not verified")


def _check_root_absent(device, path, record):
    record["stat"] = _stat(device, path)
    if not record["stat"]["absent"]:
        raise HarnessError("fixture_residual", "Fixture namespace remains after declared cleanup")


def _teardown(device, case_device, spec, sha, report, *, install_attempted, case_started, journal):
    remote = spec["app"]["remote"]
    if case_started:
        try:
            case_device.close_app()
        except (Exception, KeyboardInterrupt) as exc:
            if journal.failure is not None:
                raise
            report["cleanup_errors"].append({"action": "close_app", **_error(exc)})
        cleanup = spec["cleanup"]
        for path in cleanup["files"]:
            _cleanup_action(report, "remove_file", path, lambda record: _delete_file(device, path, record), journal=journal)
        for path in sorted(cleanup["directories"], key=lambda path: -path.count("/")):
            _cleanup_action(report, "remove_directory", path, lambda record: _delete_directory(device, path, record), journal=journal)
        for root in spec["fixture_roots"]:
            _cleanup_action(report, "check_fixture_root", root, lambda record: _check_root_absent(device, root, record))
    if install_attempted:
        _cleanup_action(report, "uninstall", remote, lambda record: _uninstall(device, remote, sha, record), journal=journal)


def _run_on_device(device, spec, fap, staged, directory, case_dir, report, journal):
    remote = spec["app"]["remote"]
    case_device = _CaseDevice(device, remote, fap, spec["cleanup"]["back_presses"], report, journal)
    if spec["version"] == 2:
        case_device.acceptance_contract = spec["acceptance"]["contract"]
    install_attempted = case_started = False
    try:
        report["probe"] = _checked(device.probe())
        report["device"] = report["probe"].get("identity")
        if journal.observer is not None or spec["version"] == 2:
            _device_uid(report["device"])
            if spec["version"] == 2 and report["device"].get("hardware.target") != "7":
                raise HarnessError("device_identity", "Required acceptance needs hardware target 7")
            journal("identity_proven", report)
        if spec.get("capabilities", {}).get("version") == 2:
            require_pinned_profile(report["device"])
        setup = report["setup"]
        _require_idle(device, setup)
        setup["remote"] = _stat(device, remote)
        for root in spec["fixture_roots"]:
            setup["fixture_roots"].append(_stat(device, root))
        if not setup["remote"]["absent"] or any(not root["absent"] for root in setup["fixture_roots"]):
            raise HarnessError("preexisting_path", "App or fixture namespace already exists",
                               details={"app": setup["remote"], "fixture_roots": setup["fixture_roots"]})
        journal("absence_proven", report)
        report["phase"] = "install"
        setup["install_intent"] = {"path": remote, "sha256": fap[2]}
        _checkpoint(directory, report)
        journal("install_started", report)
        install_attempted = True
        try:
            setup["install"] = receipt = _checked(device.install(staged, remote))
            if (receipt.get("verified") is not True or receipt.get("remote_path") != remote
                    or receipt.get("sha256") != fap[2] or receipt.get("application") != fap[1]
                    or receipt.get("remote_md5") != case_device.md5):
                raise HarnessError("install_unverified", "Install receipt does not match the verification input")
            setup["owned_fixture_roots"] = list(spec["fixture_roots"])
        except (Exception, KeyboardInterrupt) as exc:
            setup["install_error"] = _error(exc)
            raise
        finally:
            journal("install_finished", report)
        report["phase"] = "case"
        _checkpoint(directory, report)
        case_started = True
        try:
            execute_steps(spec["case"], case_device, directory, case_dir, report,
                          observer=journal if journal.observer is not None else None)
        except (Exception, KeyboardInterrupt) as exc:
            report["test_verdict"] = "ERROR"
            report["error"] = _error(exc)
            if journal.failure is None:
                journal("case_finished", report)
            raise
        checks = report["assertions"]
        verdict = "FAIL" if any(check["status"] == "FAIL" for check in checks) else (
            "PASS" if checks else "OBSERVATION"
        )
        report.update(status=verdict, test_verdict=verdict)
        journal("case_finished", report)
    finally:
        try:
            if journal.failure is None:
                _teardown(device, case_device, spec, fap[2], report,
                          install_attempted=install_attempted, case_started=case_started, journal=journal)
                if spec["version"] == 2 and install_attempted:
                    health = {"status": "STARTED"}
                    report["acceptance_evidence"]["final_health"] = health
                    try:
                        health["probe"] = _checked(device.probe())
                        health["identity"] = health["probe"].get("identity")
                        if _device_uid(health["identity"]) != _device_uid(report["device"]):
                            raise HarnessError("device_identity", "Final device identity differs from the initial probe")
                        if health["identity"].get("hardware.target") != "7":
                            raise HarnessError("device_identity", "Final device hardware target differs from the required profile")
                        health["loader"], current = _loader(device)
                        if current is not None:
                            raise HarnessError("app_busy", "Final device health requires an idle loader")
                        health["status"] = "OK"
                    except (Exception, KeyboardInterrupt) as exc:
                        health.update(status="ERROR", error=_error(exc))
                        report["cleanup_errors"].append({"action": "final_device_health", **_error(exc)})
                    journal("final_health_finished", report)
        finally:
            # The lifecycle has already attempted close. Leave transport release to Device
            # without giving its generic context cleanup another chance to send Back.
            if isinstance(device, Device):
                device._owned_app = device._owned_name = None


def _skipped(case, report):
    attempted = {step["id"] for step in report["steps"]}
    report["steps"].extend({**step, "status": "SKIPPED"} for step in case["steps"] if step["id"] not in attempted)
    pending = list(case["assertions"])
    for check in report["assertions"]:
        pending.remove({key: check[key] for key in ("step", "check", "expected")})
    report["assertions"].extend({**check, "status": "SKIPPED"} for check in pending)


def _write_summary(directory, report):
    counts = {status: sum(check["status"] == status for check in report["assertions"])
              for status in ("PASS", "FAIL", "ERROR", "SKIPPED")}
    lines = [
        "# Verification summary", "",
        f"- Overall status **{report['status']}**",
        f"- Test verdict **{report['test_verdict']}**",
        "- Assertions " + ", ".join(f"{count} {status.lower()}" for status, count in counts.items()),
        f"- Connection {report['connection']['after']}",
    ]
    acceptance = report.get("acceptance")
    if acceptance:
        lines.extend(("", "## Required acceptance", "", f"- Verdict **{acceptance['verdict']}**"))
        lines.extend(f"- {check['id']}: **{check['status']}** — {check['reason']}"
                     for check in acceptance.get("checks", []))
    if report.get("capabilities"):
        lines.extend(("", "## Capability checks", ""))
        lines.extend(f"- {check['id']}: **{check['status']}** ({check['capability']} v{check['version']})"
                     for check in report["capabilities"])
    if report["cleanup_errors"]:
        lines.extend(("", "## Cleanup errors", ""))
        lines.extend(f"- {json.dumps(error, ensure_ascii=True)}" for error in report["cleanup_errors"])
    elif report["cleanup"]["actions"]:
        lines.append("- Cleanup completed")
    else:
        lines.append("- Cleanup was not required")
    if "error" in report:
        lines.extend(("", "## Verification error", "", json.dumps(report["error"], ensure_ascii=True)))
    lines.extend(("", "## Evidence", "", "- [Lifecycle receipt](report.json)"))
    if "spec" in report:
        lines.append("- [Specification snapshot](spec.json)")
    if (directory / "build" / "build.json").is_file():
        lines.append("- [Build receipt](build/build.json)")
    if "install_input" in report:
        lines.append(f"- [Install input](install.fap) SHA-256 `{report['install_input']['sha256']}`")
    (directory / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def verify(spec_path, evidence_dir, *, port=None, timeout=5, ufbt=None, sdk_dir=None,
           build_timeout=120, device_factory=None, build_factory=None, observer=None):
    """Run a standalone verification and persist a machine-readable lifecycle receipt."""
    path = Path(spec_path).resolve()
    directory = prepare_evidence(evidence_dir)
    journal = _Journal(directory, observer)
    report = {
        "status": "ERROR", "test_verdict": "NOT_RUN", "phase": "preflight", "started": stamp(), "device": None,
        "setup": {"fixture_roots": []}, "steps": [], "assertions": [],
        "cleanup": {"actions": []}, "cleanup_errors": [],
        "connection": {"before": "unclaimed", "after": "unclaimed"}, "session_events": [],
        "acceptance": pending_acceptance(None), "acceptance_evidence": {},
    }
    spec = session = acceptance_spec = None
    try:
        _number(timeout, 0.1, 60, "timeout")
        _number(build_timeout, 0.1, 600, "build timeout")
        raw = _read_spec(path)
        # Retain the requested policy even when full schema validation rejects it.
        acceptance_spec = json.loads(raw.decode("utf-8"), object_pairs_hook=_strict_object,
                                     parse_constant=_invalid_constant)
        report["acceptance"] = pending_acceptance(acceptance_spec)
        snapshot = directory / "spec.json"
        snapshot.write_bytes(raw)
        report["spec"] = {"source": str(path), **file_record(snapshot, directory)}
        spec, local, fap = _parse_spec(raw, path.parent)
        report["spec"]["name"] = spec["name"]
        if fap is None:
            if ufbt is None or sdk_dir is None:
                raise ValueError("project verification requires explicit --ufbt and --sdk-dir")
            if directory.is_relative_to(local):
                raise ValueError("evidence must be stored outside the project")
            report["phase"] = "build"
            _checkpoint(directory, report)
            build_dir = directory / "build"
            report["build"] = build = (build_factory or build_app)(
                local, ufbt, sdk_dir, build_dir, timeout=build_timeout,
            )
            if build["status"] != "BUILT":
                report["error"] = build["error"]
                return report
            artifact = (build_dir / build["fap"]["path"]).resolve()
            if not artifact.is_relative_to(build_dir):
                raise HarnessError("build_artifact_invalid", "Build artifact is outside the build evidence")
            fap = _read_fap(artifact)
            if fap[2] != build["fap"]["sha256"]:
                raise HarnessError("artifact_hash_mismatch", "Built FAP differs from the build receipt")
        if spec["version"] == 2:
            report["acceptance_evidence"]["artifact"] = artifact_compatibility(fap[0])
        staged = directory / "install.fap"
        staged.write_bytes(fap[0])
        staged.chmod(0o444)
        report["install_input"] = {"application": fap[1], **file_record(staged, directory)}
        report["phase"] = "setup"
        _checkpoint(directory, report)
        session = (device_factory or Device)(port, directory, timeout=timeout, fixture_roots=spec["fixture_roots"])
        with session as device:
            report["connection"]["after"] = "claimed"
            _run_on_device(device, spec, fap, staged, directory, path.parent, report, journal)
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "ERROR"
        report["error"] = _error(exc)
    finally:
        if spec is not None:
            _skipped(spec["case"], report)
            report["capabilities"] = summarize_capabilities(spec.get("capabilities"), spec["case"], spec["cleanup"], report)
        if session is not None:
            report["session_events"] = events = list(getattr(session, "session_events", ()))
            connection_errors = list(getattr(session, "cleanup_errors", ()))
            report["cleanup_errors"].extend(connection_errors)
            released = any(event.get("event") == "released" for event in events)
            legacy_release = (not spec or spec["version"] == 1) and report["connection"]["after"] == "claimed"
            if released or legacy_release:
                report["connection"]["after"] = "released"
            if connection_errors:
                report["connection"]["after"] = "cleanup_error"
        if report["cleanup_errors"]:
            report["status"] = "ERROR"
        if spec is not None:
            report["capability_summary"] = capability_summary(spec.get("capabilities"), report["capabilities"], report)
            if spec.get("capabilities", {}).get("version") == 2 and report["status"] == "PASS" and not report["capability_summary"]["complete"]:
                report["status"] = "INCONCLUSIVE"

        report["acceptance"] = evaluate_acceptance(spec or acceptance_spec, report)
        verdict = report["acceptance"]["verdict"]
        if verdict in ("ERROR", "INCOMPLETE"):
            report["status"] = "ERROR"
        elif verdict == "FAIL" and report["status"] != "ERROR":
            report["status"] = "FAIL"
        report["acceptance_verdict"] = verdict
        if spec is not None and spec["version"] == 2 and journal.failure is None:
            try:
                journal("acceptance_finished", report)
            except (Exception, KeyboardInterrupt) as exc:
                report["status"] = "ERROR"
                report["error"] = _error(exc)
                report["acceptance"]["verdict"] = report["acceptance_verdict"] = "ERROR"
        report["phase"] = "finished"
        report["finished"] = stamp()
        _write_summary(directory, report)
        report["artifacts"] = [file_record(item, directory) for item in sorted(_artifacts(directory))
                               if item.name != "report.json" or item.parent != directory]
        _checkpoint(directory, report)
        (directory / EVIDENCE_RESERVATION).rmdir()
    return report
