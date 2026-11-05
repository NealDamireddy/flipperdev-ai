"""Durable local verification jobs with explicit recovery and whole-attempt retries."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

from .build import build_app
from .capabilities import bind_artifact
from .errors import HarnessError
from .job_store import JobStore, durable_file, encode, sync_directory
from .runner import _integer, _number, error_record, stamp
from .verification import _parse_spec, _read_fap, _read_spec, verify


SPEC = "spec.json"
ARTIFACT = "app.fap"
TERMINAL = frozenset(("PASS", "FAIL", "OBSERVATION"))
IN_PROGRESS = {"RUNNING": "attempt", "RECOVERING": "recovery"}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def create_job(spec_path, job_dir, *, ufbt=None, sdk_dir=None, build_timeout=120,
               max_attempts=3, max_recoveries=5, build_factory=None):
    """Build if necessary and freeze the verified inputs before publishing READY."""
    _integer(max_attempts, 1, 9999, "max attempts")
    _integer(max_recoveries, 1, 9999, "max recoveries")
    _number(build_timeout, 0.1, 600, "build timeout")
    path = Path(spec_path).resolve()
    raw = _read_spec(path)
    spec, local, fap = _parse_spec(raw, path.parent)
    store = JobStore(job_dir)
    directory = store.directory
    if fap is None:
        if ufbt is None or sdk_dir is None:
            raise ValueError("project verification requires explicit --ufbt and --sdk-dir")
        if directory.is_relative_to(local):
            raise ValueError("job directory must be outside the project")
    directory.mkdir(mode=0o700)
    sync_directory(directory.parent)
    with store.lease(exclusive=True, initialize=True):
        manifest = {
            "version": 1, "name": spec["name"], "created": stamp(),
            "max_attempts": max_attempts, "max_recoveries": max_recoveries,
            "source_spec": {"path": str(path), "sha256": _digest(raw)},
        }
        if fap is None:
            build_dir = directory / "build"
            build = (build_factory or build_app)(local, ufbt, sdk_dir, build_dir, timeout=build_timeout)
            if build["status"] != "BUILT":
                failure = build["error"]
                raise HarnessError(failure["code"], failure["message"], details=failure.get("details"))
            artifact = (build_dir / build["fap"]["path"]).resolve()
            if not artifact.is_relative_to(build_dir):
                raise HarnessError("build_artifact_invalid", "Build artifact is outside the build evidence")
            fap = _read_fap(artifact)
            if fap[2] != build["fap"]["sha256"]:
                raise HarnessError("artifact_hash_mismatch", "Built FAP differs from the build receipt")
            manifest["build"] = "build/build.json"
        bind_artifact(spec, {"artifact": ARTIFACT, "remote": spec["app"]["remote"], "sha256": fap[2]})
        frozen = (encode(spec) + "\n").encode()
        durable_file(directory / ARTIFACT, fap[0], readonly=True)
        _parse_spec(frozen, directory)
        durable_file(directory / SPEC, frozen, readonly=True)
        (directory / "attempts").mkdir()
        (directory / "recoveries").mkdir()
        manifest["spec"] = {"path": SPEC, "sha256": _digest(frozen)}
        manifest["artifact"] = {"path": ARTIFACT, "sha256": fap[2], "size": len(fap[0]), "application": fap[1]}
        sync_directory(directory)
        store.initialize(manifest)
        return _summarize(store)


def _frozen_spec(store, manifest):
    spec_path = store.directory / SPEC
    fap_path = store.directory / ARTIFACT
    if spec_path.is_symlink() or fap_path.is_symlink():
        raise HarnessError("job_input_changed", "Frozen job inputs must be regular files")
    try:
        raw = _read_spec(spec_path)
        if _digest(raw) != manifest["spec"]["sha256"]:
            raise ValueError("frozen specification SHA-256 differs from the job manifest")
        _, _, fap = _parse_spec(raw, store.directory)
        if fap is None or fap[2] != manifest["artifact"]["sha256"]:
            raise ValueError("frozen FAP SHA-256 differs from the job manifest")
    except (OSError, ValueError, HarnessError) as exc:
        raise HarnessError("job_input_changed", "Frozen job inputs no longer match their manifest",
                           details={"reason": error_record(exc)}) from exc
    return spec_path


def _partition(operations):
    attempts = [operation for operation in operations if operation["kind"] == "attempt"]
    recoveries = [operation for operation in operations if operation["kind"] == "recovery"]
    return attempts, recoveries


def _evidence_path(kind, number):
    group = {"attempt": "attempts", "recovery": "recoveries"}[kind]
    return f"{group}/{number:04d}"


def _operation_view(operation):
    row = {key: operation[key] for key in ("number", "attempt", "state", "started", "finished")}
    row["checkpoint"] = operation["event"]
    row["evidence_dir"] = _evidence_path(operation["kind"], operation["number"])
    row.update({key: operation["report"][key] for key in
                ("status", "test_verdict", "acceptance", "acceptance_verdict", "recovery_verdict", "error", "engine_error", "cleanup_errors")
                if key in operation["report"]})
    return row


def _view(store, snapshot, active=False):
    manifest, state, operations, device_uid = snapshot
    attempts, recoveries = _partition(operations)
    persisted_state = state
    if state in IN_PROGRESS and not active:
        state = "INTERRUPTED"
    if state in TERMINAL:
        status = state
    elif state in ("INTERRUPTED", "NEEDS_OPERATOR", "ERROR"):
        status = "ERROR"
    else:
        status = "OK"
    result = {
        "status": status, "job_state": state, "persisted_state": persisted_state,
        "job_dir": str(store.directory), "active": active, "manifest": manifest, "device_uid": device_uid,
        "test_verdict": attempts[-1]["report"].get("test_verdict", "NOT_RUN") if attempts else "NOT_RUN",
        "acceptance": attempts[-1]["report"].get("acceptance") if attempts else None,
        "acceptance_verdict": attempts[-1]["report"].get("acceptance", {}).get("verdict", "NOT_RUN") if attempts else "NOT_RUN",
        "attempts": [_operation_view(row) for row in attempts],
        "recoveries": [_operation_view(row) for row in recoveries],
        "remaining_attempts": manifest["max_attempts"] - len(attempts),
        "remaining_recoveries": manifest["max_recoveries"] - len(recoveries),
    }
    if state == "INTERRUPTED" and persisted_state in IN_PROGRESS:
        rows = result["attempts"] if persisted_state == "RUNNING" else result["recoveries"]
        rows[-1]["state"] = "INTERRUPTED"
    return result


def job_status(job_dir):
    """Read one transaction snapshot and distinguish live ownership from stale state."""
    store = JobStore(job_dir)
    with store.lease(exclusive=False) as unlocked:
        return _view(store, store.snapshot(), active=not unlocked)


def _replace_file(directory, name, contents):
    descriptor, temp = tempfile.mkstemp(prefix=f".{name}.", dir=directory)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, directory / name)
    finally:
        Path(temp).unlink(missing_ok=True)


def _summarize(store):
    result = _view(store, store.snapshot())
    lines = [
        "# Verification job", "",
        f"- Job state **{result['job_state']}**",
        f"- Latest test verdict **{result['test_verdict']}**",
        f"- Attempt budget remaining {result['remaining_attempts']}",
        f"- Recovery budget remaining {result['remaining_recoveries']}",
        "- [Job summary JSON](jobsummary.json)", "",
    ]
    for key, heading in (("attempts", "Attempts"), ("recoveries", "Recoveries")):
        if result[key]:
            lines.extend((f"## {heading}", ""))
            for row in result[key]:
                lines.append(f"- [{row['number']:04d}]({row['evidence_dir']}/) **{row['state']}** "
                             f"at `{row['checkpoint']}`")
            lines.append("")
    _replace_file(store.directory, "jobsummary.json",
                  (json.dumps(result, indent=2, allow_nan=False) + "\n").encode())
    _replace_file(store.directory, "summary.md", ("\n".join(lines) + "\n").encode())
    sync_directory(store.directory)
    return result


def _settle(store):
    snapshot = store.snapshot()
    _, state, operations, _ = snapshot
    if state in IN_PROGRESS:
        kind = IN_PROGRESS[state]
        operation = next(row for row in reversed(operations) if row["kind"] == kind)
        store.finish(kind, operation["number"], "INTERRUPTED", operation["report"],
                     event=f"{kind}_interrupted")
        return store.snapshot()
    return snapshot


def _observe(store, kind, number, manifest):
    def observer(event, report):
        device_uid = None
        if kind == "attempt" and event == "identity_proven":
            if (report["spec"]["sha256"] != manifest["spec"]["sha256"]
                    or report["install_input"]["sha256"] != manifest["artifact"]["sha256"]):
                raise HarnessError("job_input_changed", "Verification inputs differ from the job manifest")
            device_uid = report["device"]["hardware.uid"]
        store.checkpoint(kind, number, event, report, device_uid=device_uid)
    return observer


def _save_unexpected_error(store, kind, number, exc):
    # Keep the last ownership checkpoint intact if the engine or its evidence writer aborts.
    _, _, rows, _ = store.snapshot()
    row = next(row for row in rows if row["kind"] == kind and row["number"] == number)
    error = ({"code": "cancelled", "message": f"{kind} interrupted"} if isinstance(exc, KeyboardInterrupt)
             else error_record(exc))
    store.finish(kind, number, "INTERRUPTED", {**row["report"], "engine_error": error},
                 event=f"{kind}_interrupted")


def _run(store, *, port, timeout, device_factory):
    manifest, state, operations, _ = _settle(store)
    if state in TERMINAL:
        return _summarize(store)
    if state not in ("READY", "RECOVERED"):
        return _blocked(store, "job_recovery_required", "Recover the prior attempt before starting a new one")
    attempts, _ = _partition(operations)
    if len(attempts) >= manifest["max_attempts"]:
        return _blocked(store, "attempt_budget_exhausted", "Job has used its attempt budget")
    spec = _frozen_spec(store, manifest)
    number = len(attempts) + 1
    store.reserve("attempt", number, number)
    try:
        report = verify(spec, store.directory / _evidence_path("attempt", number),
                        port=port, timeout=timeout, device_factory=device_factory,
                        observer=_observe(store, "attempt", number, manifest))
    except (Exception, KeyboardInterrupt) as exc:
        _save_unexpected_error(store, "attempt", number, exc)
    else:
        state = report["status"] if report["status"] in TERMINAL else "ERROR"
        store.finish("attempt", number, state, report)
    return _summarize(store)


def _blocked(store, code, message):
    result = _summarize(store)
    return {**result, "status": "ERROR", "error": {"code": code, "message": message}}


def _recover(store, *, port, timeout, device_factory):
    manifest, state, operations, _ = _settle(store)
    if state in TERMINAL or state in ("READY", "RECOVERED"):
        return _summarize(store)
    attempts, recoveries = _partition(operations)
    if len(recoveries) >= manifest["max_recoveries"]:
        return _blocked(store, "recovery_budget_exhausted", "Job has used its recovery budget")
    spec = _frozen_spec(store, manifest)
    attempt = attempts[-1]
    original = attempt["report"]
    prior = [row for row in recoveries if row["attempt"] == attempt["number"]]
    previous = next((row["report"] for row in reversed(prior) if "original_checkpoint" in row["report"]), None)
    checkpoint = {**previous, "original_checkpoint": original} if previous is not None else original
    number = len(recoveries) + 1
    store.reserve("recovery", number, attempt["number"])
    try:
        from .recovery import recover_attempt

        report = recover_attempt(spec, checkpoint, store.directory / _evidence_path("recovery", number),
                                 port=port, timeout=timeout, device_factory=device_factory,
                                 observer=_observe(store, "recovery", number, manifest),
                                 mutation_authorized=bool(attempt["mutation_authorized"]),
                                 attempt_back_intents=attempt["back_intents"],
                                 recovery_back_intents=sum(row["back_intents"] for row in prior))
    except (Exception, KeyboardInterrupt) as exc:
        _save_unexpected_error(store, "recovery", number, exc)
    else:
        clean = report["status"] == "OK" and report.get("recovery_verdict") == "CLEAN"
        state = "NEEDS_OPERATOR"
        if clean:
            state = "FAIL" if original.get("test_verdict") == "FAIL" else "RECOVERED"
        store.finish("recovery", number, state, report, operation_state="CLEAN" if clean else state)
    return _summarize(store)


def _operate(job_dir, action, *, port, timeout, device_factory):
    _number(timeout, 0.1, 60, "timeout")
    store = JobStore(job_dir)
    with store.lease(exclusive=True):
        if action != "run":
            result = _recover(store, port=port, timeout=timeout, device_factory=device_factory)
            if action == "recover" or result["job_state"] not in ("READY", "RECOVERED") or result["status"] != "OK":
                return result
        return _run(store, port=port, timeout=timeout, device_factory=device_factory)


def run_job(job_dir, *, port=None, timeout=5, device_factory=None):
    return _operate(job_dir, "run", port=port, timeout=timeout, device_factory=device_factory)


def recover_job(job_dir, *, port=None, timeout=5, device_factory=None):
    return _operate(job_dir, "recover", port=port, timeout=timeout, device_factory=device_factory)


def resume_job(job_dir, *, port=None, timeout=5, device_factory=None):
    return _operate(job_dir, "resume", port=port, timeout=timeout, device_factory=device_factory)
