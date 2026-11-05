"""Standalone controller: bounded reasoning, immutable tests, and durable hardware jobs."""

import json
from copy import deepcopy
from pathlib import Path
from sqlite3 import Error as SQLiteError

from . import jobs
from .build import build_app
from .controller_store import ControllerStore, decode, digest, json_bytes, read_bytes
from .errors import HarnessError
from .policy import artifact_compatibility
from .job_store import durable_file, sync_directory
from .runner import MAX_CASE_BYTES, _integer, _members, _number, _text, error_record, stamp
from .verification import _parse_spec, _read_fap, _read_spec

BUDGETS = {
    "model_calls": (2, 8, 3),
    "model_timeout": (1, 300, 120),
    "max_steps": (1, 120, 120),
    "max_assertions": (1, 120, 120),
    "max_wait_seconds": (0, 600, 120),
    "max_attempts": (1, 3, 2),
    "max_recoveries": (1, 3, 2),
}
MAX_INPUT_FILES = 8
MAX_INPUT_BYTES = 16 * 1024
MAX_ALL_INPUT_BYTES = 48 * 1024
MAX_REPORT_BYTES = 4 * 1024 * 1024
BUSY = {"PROPOSING", "CREATING_JOB", "EXECUTING", "ANALYZING"}
FINISHED = {"PASS", "FAIL", "OBSERVATION"}
PHASES = BUSY | FINISHED | {"READY", "PROPOSED", "MODEL_ERROR", "NEEDS_OPERATOR", "BLOCKED_EXPECTATION"}


def _budgets(overrides):
    if not isinstance(overrides, dict) or overrides.keys() - BUDGETS.keys():
        raise ValueError("unknown controller budget")
    values = {}
    for key, (low, high, default) in BUDGETS.items():
        value = overrides.get(key, default)
        _integer(value, low, high, key)
        values[key] = value
    return values


def _selected(path, base):
    _text(path, "input path", max_length=4096)
    relative = Path(path)
    if relative.is_absolute():
        raise ValueError("input paths must be relative to the objective")
    candidate = base / relative
    # Reject symlink hops rather than resolving them into an unintended input.
    cursor = base
    for part in relative.parts:
        cursor = cursor.parent if part == ".." else cursor / part
        if cursor.is_symlink():
            raise ValueError(f"symlink input is not permitted: {relative.name}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(base):
        raise ValueError("objective inputs must be within its directory")
    return resolved


def _case_budget(spec, budgets):
    case = spec["case"]
    if not case["assertions"]:
        raise ValueError("controller requires at least one baseline deterministic assertion")
    for key, budget in (("steps", "max_steps"), ("assertions", "max_assertions")):
        if len(case[key]) > budgets[budget]:
            raise ValueError(f"case exceeds {budget}")
    if sum(s["args"].get("seconds", s["args"].get("timeout_seconds", 0)) for s in case["steps"] if s["action"] in ("wait", "logs", "observe_state")) > budgets["max_wait_seconds"]:
        raise ValueError("case exceeds max_wait_seconds")


def create_controller(objective_path, directory, *, ufbt=None, sdk_dir=None,
                      build_timeout=120, build_factory=None):
    """Validate user inputs, then freeze the baseline, artifact and selected text without USB."""
    objective_path = Path(objective_path).absolute()
    raw = read_bytes(objective_path, 32 * 1024)
    base = objective_path.parent.resolve()
    objective = decode(raw)
    profile = isinstance(objective, dict) and objective.get("version") == 2
    required = {"version", "objective", "contract" if profile else "spec"}
    if (not isinstance(objective, dict) or not required <= objective.keys()
            or objective.keys() - required - {"context_files", "budgets"}):
        raise ValueError("objective requires version, objective and spec; context_files and budgets are optional")
    _integer(objective["version"], 1, 2, "objective version")
    _text(objective["objective"], "objective", max_length=4096)
    budgets = _budgets(objective.get("budgets", {}))
    spec_path = _selected(objective["contract" if profile else "spec"], base)
    raw_spec = _read_spec(spec_path)
    contract = None
    if profile:
        from .capability_contract import validate_contract
        from .capability_compile import scaffold_spec
        contract = validate_contract(decode(raw_spec))
        baseline, local, fap = _parse_spec(json_bytes(scaffold_spec(contract)), spec_path.parent)
    else:
        baseline, local, fap = _parse_spec(raw_spec, spec_path.parent)
        _case_budget(baseline, budgets)
    _number(build_timeout, .1, 600, "build timeout")
    if fap is None and (ufbt is None or sdk_dir is None):
        raise ValueError("source controller requires explicit --ufbt and --sdk-dir")
    context = objective.get("context_files", [])
    if not isinstance(context, list) or len(context) > MAX_INPUT_FILES:
        raise ValueError("context_files must be a list of at most eight text paths")
    selected = []
    seen = set()
    total = 0
    for entry in context:
        path = _selected(entry, base)
        if any(part.startswith(".") for part in path.relative_to(base).parts):
            raise ValueError("hidden context files and directories are not permitted")
        if path in seen:
            raise ValueError("duplicate context file")
        seen.add(path)
        data = read_bytes(path, MAX_INPUT_BYTES)
        text = data.decode("utf-8")
        if "\0" in text:
            raise ValueError("context files must be UTF-8 text")
        total += len(data)
        if total > MAX_ALL_INPUT_BYTES:
            raise ValueError("context files exceed total byte limit")
        selected.append((path.name, data))

    store = ControllerStore(directory)
    directory = store.directory
    if fap is None and directory.is_relative_to(local):
        raise ValueError("controller directory must be outside the app project")
    directory.mkdir(mode=0o700)
    sync_directory(directory.parent)
    with store.lease(exclusive=True, initialize=True):
        if fap is None:
            build_dir = directory / "build"
            built = (build_factory or build_app)(local, ufbt, sdk_dir, build_dir, timeout=build_timeout)
            if built["status"] != "BUILT":
                error = built["error"]
                raise HarnessError(error["code"], error["message"], details=error.get("details"))
            artifact = (build_dir / built["fap"]["path"]).resolve()
            if not artifact.is_relative_to(build_dir):
                raise ValueError("build returned artifact outside build directory")
            fap = _read_fap(artifact)
            if fap[2] != built["fap"]["sha256"]:
                raise HarnessError("artifact_hash_mismatch", "Built FAP differs from build receipt")
        if baseline["version"] == 2:
            artifact_compatibility(fap[0])
        from .capabilities import bind_artifact
        bind_artifact(baseline, {"artifact": "app.fap", "sha256": fap[2], "remote": baseline["app"]["remote"]})
        if contract is not None:
            contract["app"] = deepcopy(baseline["app"])
            durable_file(directory / "contract.json", json_bytes(contract), readonly=True)
        frozen = json_bytes(baseline)
        durable_file(directory / "app.fap", fap[0], readonly=True)
        durable_file(directory / "baseline.json", frozen, readonly=True)
        durable_file(directory / "objective.json", raw, readonly=True)
        durable_file(directory / "input-spec.json", raw_spec, readonly=True)
        inputs = []
        for i, (name, data) in enumerate(selected, 1):
            key = f"input-{i:03d}"
            durable_file(directory / (key + ".txt"), data, readonly=True)
            inputs.append({"id": key, "name": name, "sha256": digest(data)})
        state = {
            "version": 1, "created": stamp(), "phase": "READY",
            "objective": objective["objective"], "budgets": budgets,
            "inputs": inputs, "objective_sha256": digest(raw), "source_spec_sha256": digest(raw_spec),
            "baseline_sha256": digest(frozen), "artifact_sha256": fap[2], "calls": [],
            "proposal": None, "job_binding": None, "analysis": None, "error": None,
        }
        if contract is not None:
            state["contract_sha256"] = digest(json_bytes(contract))
        store.write(state)
        return _view(store, state, False)


def _require_hash(directory, name, sha, limit):
    data = read_bytes(directory / name, limit)
    if digest(data) != sha:
        raise HarnessError("controller_input_changed", f"Frozen controller input differs: {name}")
    return data


def _context(store, state):
    directory = store.directory
    baseline = _require_hash(directory, "baseline.json", state["baseline_sha256"], MAX_CASE_BYTES)
    objective = decode(_require_hash(directory, "objective.json", state["objective_sha256"], 32 * 1024))
    if (state["objective"] != objective["objective"] or state["budgets"] != _budgets(objective.get("budgets", {}))
            or len(state["inputs"]) != len(objective.get("context_files", []))):
        raise HarnessError("controller_input_changed", "Controller state differs from its frozen objective")
    _require_hash(directory, "input-spec.json", state["source_spec_sha256"], MAX_CASE_BYTES)
    _require_hash(directory, "app.fap", state["artifact_sha256"], 8 * 1024 * 1024)
    parsed, _, _ = _parse_spec(baseline, directory)
    inputs = {}
    for i, record in enumerate(state["inputs"], 1):
        key = f"input-{i:03d}"
        if record["id"] != key:
            raise ValueError("invalid controller context index")
        data = _require_hash(directory, key + ".txt", record["sha256"], MAX_INPUT_BYTES)
        inputs[key] = {"name": record["name"], "sha256": record["sha256"], "text": data.decode("utf-8")}
    context = {"objective": state["objective"], "baseline": parsed, "inputs": inputs,
               "budgets": state["budgets"]}
    if objective["version"] == 2:
        from .capability_contract import validate_contract
        contract = validate_contract(decode(_require_hash(directory, "contract.json", state["contract_sha256"], MAX_CASE_BYTES)))
        if contract["app"] != parsed["app"]:
            raise ValueError("contract artifact differs from frozen baseline")
        context["contract"] = contract
    return context


def _state(store):
    state = store.read()
    if state["phase"] not in PHASES or _budgets(state["budgets"]) != state["budgets"]:
        raise ValueError("invalid controller phase or budgets")
    if not isinstance(state["calls"], list) or len(state["calls"]) > state["budgets"]["model_calls"]:
        raise ValueError("invalid controller model call journal")
    for i, call in enumerate(state["calls"], 1):
        if (call["number"] != i or call["phase"] not in ("proposal", "navigation", "analysis")
                or call["state"] not in ("STARTED", "DONE", "ERROR", "INTERRUPTED")):
            raise ValueError("invalid controller model call")
    return state


def _proposal_path(state, directory):
    call = state["proposal"]["call"]
    _integer(call, 1, len(state["calls"]), "proposal call")
    if state["calls"][call - 1]["phase"] not in ("proposal", "navigation") or state["calls"][call - 1]["state"] != "DONE":
        raise ValueError("invalid accepted proposal call")
    return directory / f"proposal-{call:03d}.verify.json"


def _job_status(store, state):
    path = store.directory / "job"
    if not path.exists() and not path.is_symlink():
        if (state.get("job_binding") is not None or state["phase"] in FINISHED | {"EXECUTING", "ANALYZING"}
                or any(call["phase"] == "analysis" for call in state["calls"])):
            raise HarnessError("controller_job_missing", "Controller's durable job is missing")
        return None
    if path.is_symlink() or state["proposal"] is None:
        raise HarnessError("controller_job_mismatch", "Unexpected durable job in controller directory")
    job = jobs.job_status(path)
    manifest = job["manifest"]
    if state.get("job_binding") is not None and _job_binding(job) != state["job_binding"]:
        raise HarnessError("controller_job_mismatch", "Durable job binding differs from the original job")
    if (manifest["source_spec"]["sha256"] != state["proposal"]["sha256"]
            or manifest["artifact"]["sha256"] != state["artifact_sha256"]
            or manifest["max_attempts"] != state["budgets"]["max_attempts"]
            or manifest["max_recoveries"] != state["budgets"]["max_recoveries"]):
        raise HarnessError("controller_job_mismatch", "Durable job is not bound to this accepted proposal")
    proposal = _proposal_path(state, store.directory)
    expected = decode(_require_hash(store.directory, proposal.name, state["proposal"]["sha256"], MAX_CASE_BYTES))
    actual = decode(_require_hash(path, jobs.SPEC, manifest["spec"]["sha256"], MAX_CASE_BYTES))
    # The job engine reorders app fields when freezing its artifact. Compare
    # canonical JSON to distinguish boolean and numeric values in case fields.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise HarnessError("controller_job_mismatch", "Frozen durable job differs from the accepted specification")
    return job


def _job_binding(job):
    return {"created": job["manifest"]["created"], "spec_sha256": job["manifest"]["spec"]["sha256"]}


def _view(store, state, active):
    phase = state["phase"]
    visible = "INTERRUPTED" if phase in BUSY and not active else phase
    try:
        job = _job_status(store, state)
        job_error = None
    except (OSError, ValueError, HarnessError, SQLiteError) as exc:
        job, job_error = None, error_record(exc)
    if job_error is not None or (phase in FINISHED and job["job_state"] != phase):
        visible = "NEEDS_OPERATOR"
    authoritative = job["job_state"] if job is not None and job["job_state"] in FINISHED else None
    status = authoritative or ("ERROR" if visible in {"INTERRUPTED", "MODEL_ERROR", "NEEDS_OPERATOR", "BLOCKED_EXPECTATION"} or job_error else "OK")
    return {
        "status": status, "controller_state": visible, "persisted_state": phase,
        "active": active, "controller_dir": str(store.directory), "objective": state["objective"],
        "budgets": state["budgets"], "remaining_model_calls": state["budgets"]["model_calls"] - len(state["calls"]),
        "model_calls": state["calls"], "proposal": state["proposal"],
        "job": job, "job_error": job_error, "test_verdict": job["test_verdict"] if job else "NOT_RUN",
        "acceptance": job.get("acceptance") if job else None,
        "acceptance_verdict": job.get("acceptance_verdict", "NOT_RUN") if job else "NOT_RUN",
        "analysis": state["analysis"], "error": state["error"],
        "ambiguities": state.get("ambiguities", []),
    }


def controller_status(directory):
    store = ControllerStore(directory)
    with store.lease(exclusive=False) as unlocked:
        return _view(store, _state(store), not unlocked)


def _validate_proposal(response, baseline, budgets, directory):
    _members(response, ("rationale", "steps", "assertions"), "proposal")
    _text(response["rationale"], "proposal rationale", max_length=4096)
    if not isinstance(response["steps"], list) or not isinstance(response["assertions"], list):
        raise ValueError("proposal steps and assertions must be lists")
    if any(isinstance(step, dict) and step.get("action") in ("write_new_fixture", "remove_fixture_file")
           for step in response["steps"]):
        raise ValueError("proposed steps cannot mutate fixture files directly")
    candidate = deepcopy(baseline)
    for key in ("steps", "assertions"):
        if len(candidate["case"][key]) + len(response[key]) > budgets["max_" + key]:
            raise ValueError(f"proposal exceeds max_{key}")
        candidate["case"][key].extend(response[key])
    raw = json_bytes(candidate)
    if len(raw) > MAX_CASE_BYTES:
        raise ValueError("proposed specification exceeds size limit")
    validated, _, _ = _parse_spec(raw, directory)
    _case_budget(validated, budgets)
    return raw


def _clip(value, max_bytes=2048):
    raw = json_bytes(value)
    if len(raw) <= max_bytes:
        return value
    return {"truncated": raw[:max_bytes].decode("utf-8", "replace"), "sha256": digest(raw)}


def _analysis_context(store, job, context):
    attempt = job["attempts"][-1] if job["attempts"] else None
    result = {"job_state": job["job_state"], "test_verdict": job["test_verdict"],
              "acceptance_verdict": job.get("acceptance_verdict", "NOT_RUN")}
    evidence = {"job-status": result}
    if attempt:
        number = attempt["number"]
        _integer(number, 1, 3, "attempt number")
        report_path = store.directory / "job" / "attempts" / f"{number:04d}" / "report.json"
        if report_path.exists():
            if report_path.resolve() != report_path:
                raise ValueError("unexpected symlink in job evidence")
            raw = read_bytes(report_path, MAX_REPORT_BYTES)
            report = decode(raw)
            evidence["attempt-report"] = {
                "sha256": digest(raw), "attempt": number, "status": report.get("status"),
                "test_verdict": report.get("test_verdict"),
                "cleanup_error_codes": [item.get("code", "unknown") for item in report.get("cleanup_errors", [])],
            }
            acceptance = report.get("acceptance", {})
            if acceptance:
                evidence["required-acceptance"] = {"policy": acceptance.get("policy"),
                                                   "verdict": acceptance.get("verdict")}
                for check in acceptance.get("checks", []):
                    evidence[f"required-{check['id']}"] = _clip(check)
            for i, item in enumerate(report.get("capabilities", [])[:32], 1):
                evidence[f"capability-{i:03d}"] = _clip(item)
            for i, item in enumerate(report.get("assertions", [])[:120], 1):
                evidence[f"assertion-{i:03d}"] = _clip(
                    {key: item[key] for key in ("step", "check", "expected", "observed", "status") if key in item})
            for i, item in enumerate(report.get("steps", [])[:120], 1):
                evidence[f"step-{i:03d}"] = {
                    key: item[key] for key in ("id", "action", "status") if key in item
                }
    # Priority is preserved: authoritative summary, then assertion results, then steps.
    bounded = {}
    total = 0
    for key, item in evidence.items():
        total += len(json_bytes(item))
        if total > 48 * 1024:
            break
        bounded[key] = item
    return {**context, "result": result, "evidence": bounded}


def _validate_analysis(response, evidence):
    _members(response, ("summary", "findings", "next_action"), "analysis")
    _text(response["summary"], "analysis summary", max_length=4096)
    if response["next_action"] not in ("stop", "operator"):
        raise ValueError("analysis next_action must be stop or operator")
    if not isinstance(response["findings"], list) or len(response["findings"]) > 12:
        raise ValueError("analysis findings must be a list of at most 12 entries")
    for finding in response["findings"]:
        _members(finding, ("observation", "evidence"), "analysis finding")
        _text(finding["observation"], "analysis observation", max_length=1024)
        refs = finding["evidence"]
        if (not isinstance(refs, list) or not 1 <= len(refs) <= 12
                or any(not isinstance(ref, str) or ref not in evidence for ref in refs)
                or len(set(refs)) != len(refs)):
            raise ValueError("analysis finding cites unknown or missing evidence")


def _checkpoint(store, state, phase, error=None):
    state.update(phase=phase, error=error)
    store.write(state)


def _model_call(store, state, provider, phase, context, finalize):
    budget = state["budgets"]["model_calls"]
    if len(state["calls"]) >= budget:
        _checkpoint(store, state, "MODEL_ERROR", {"code": "model_budget_exhausted", "message": "Model call budget exhausted"})
        return False
    number = len(state["calls"]) + 1
    call = {"number": number, "phase": phase, "state": "STARTED", "started": stamp(),
            "evidence_dir": f"model-{number:03d}"}
    state["calls"].append(call)
    _checkpoint(store, state, "PROPOSING" if phase in ("proposal", "navigation") else "ANALYZING")
    try:
        request = json_bytes(context)
        request_path = store.directory / f"model-{number:03d}.context.json"
        durable_file(request_path, request, readonly=True)
        sync_directory(store.directory)
        call["context"] = {"path": request_path.name, "sha256": digest(request)}
        store.write(state)
        response = provider.complete(phase, deepcopy(context), store.directory / call["evidence_dir"],
                                     state["budgets"]["model_timeout"])
        if len(json_bytes(response)) > MAX_CASE_BYTES:
            raise ValueError("model response exceeds size limit")
        next_phase = finalize(number, response)
    except (Exception, KeyboardInterrupt) as exc:
        error = ({"code": "cancelled", "message": "Model call interrupted"} if isinstance(exc, KeyboardInterrupt)
                 else error_record(exc))
        call.update(state="ERROR", finished=stamp(), error=error)
        _checkpoint(store, state, "MODEL_ERROR", error)
        return False
    call.update(state="DONE", finished=stamp())
    _checkpoint(store, state, next_phase)
    return True


def _operate(directory, *, provider, resume, port, timeout, device_factory):
    _number(timeout, .1, 60, "timeout")
    store = ControllerStore(directory)
    with store.lease(exclusive=True):
        state = _state(store)
        phase = state["phase"]
        if phase in FINISHED | {"BLOCKED_EXPECTATION"}:
            return _view(store, state, False)
        if phase in BUSY | {"MODEL_ERROR", "NEEDS_OPERATOR"} and not resume:
            result = _view(store, state, False)
            return {**result, "error": result["error"] or {"code": "controller_resume_required",
                                                          "message": "Use controller-resume to continue"}}
        try:
            context = _context(store, state)
        except (OSError, ValueError, HarnessError) as exc:
            _checkpoint(store, state, "MODEL_ERROR", error_record(exc))
            return _view(store, state, False)
        for call in state["calls"]:
            if call["state"] == "STARTED":
                call.update(state="INTERRUPTED", finished=stamp())
                store.write(state)

        if state["proposal"] is None:
            # Keep one model slot available for analysis of any executed test.
            if len(state["calls"]) >= state["budgets"]["model_calls"] - 1:
                _checkpoint(store, state, "MODEL_ERROR", {"code": "model_budget_exhausted",
                            "message": "No proposal call remains with an analysis slot reserved"})
                return _view(store, state, False)

            def accept_proposal(number, response):
                if "contract" in context:
                    from .capability_compile import compile_contract
                    from .reasoning import SCHEMAS, _schema_matches
                    if not _schema_matches(response, SCHEMAS["navigation"]):
                        raise ValueError("invalid navigation response")
                    if response["ambiguities"]:
                        ids = {r["id"] for r in context["contract"]["requirements"]}
                        if any(a["requirement_id"] not in ids for a in response["ambiguities"]):
                            raise ValueError("ambiguity references unknown requirement")
                        state["ambiguities"] = response["ambiguities"]
                        durable_file(store.directory / f"ambiguities-{number:03d}.json", json_bytes(response), readonly=True)
                        return "BLOCKED_EXPECTATION"
                    candidate = json_bytes(compile_contract(context["contract"], routes=response["routes"]))
                    validated, _, _ = _parse_spec(candidate, store.directory)
                    _case_budget(validated, state["budgets"])
                else:
                    candidate = _validate_proposal(response, context["baseline"], state["budgets"], store.directory)
                path = store.directory / f"proposal-{number:03d}.verify.json"
                durable_file(path, candidate, readonly=True)
                sync_directory(store.directory)
                state["proposal"] = {"call": number, "path": path.name, "sha256": digest(candidate),
                                     "rationale": response["rationale"]}
                return "PROPOSED"

            if not _model_call(store, state, provider, "navigation" if "contract" in context else "proposal", context, accept_proposal):
                return _view(store, state, False)

        if state["phase"] == "BLOCKED_EXPECTATION":
            return _view(store, state, False)

        # Bind every operation to the controller's accepted proposal. A crash
        # after job creation is reconciled by adopting the committed job.
        path = _proposal_path(state, store.directory)
        _require_hash(store.directory, path.name, state["proposal"]["sha256"], MAX_CASE_BYTES)
        try:
            job = _job_status(store, state)
            if job is None:
                _checkpoint(store, state, "CREATING_JOB")
                jobs.create_job(path, store.directory / "job", max_attempts=state["budgets"]["max_attempts"],
                                max_recoveries=state["budgets"]["max_recoveries"])
                job = _job_status(store, state)
            if state.get("job_binding") is None:
                state["job_binding"] = _job_binding(job)
                store.write(state)
            if job["job_state"] not in FINISHED:
                if job["active"]:
                    raise HarnessError("job_busy", "The durable job is still active")
                _checkpoint(store, state, "EXECUTING")
                job_path = store.directory / "job"
                operation = jobs.resume_job if resume else jobs.run_job
                job = operation(job_path, port=port, timeout=timeout, device_factory=device_factory)
            if job["job_state"] not in FINISHED:
                _checkpoint(store, state, "NEEDS_OPERATOR", job.get("error") or {
                    "code": "job_needs_recovery", "message": "Inspect the durable job and explicitly resume recovery"})
                return _view(store, state, False)
        except (Exception, KeyboardInterrupt) as exc:
            error = ({"code": "cancelled", "message": "Controller operation interrupted"} if isinstance(exc, KeyboardInterrupt)
                     else error_record(exc))
            _checkpoint(store, state, "NEEDS_OPERATOR", error)
            return _view(store, state, False)

        def accept_analysis(number, response):
            _validate_analysis(response, analysis_context["evidence"])
            state["analysis"] = {"call": number, **response}
            return job["job_state"]

        try:
            analysis_context = _analysis_context(store, job, context)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, HarnessError) as exc:
            _checkpoint(store, state, "MODEL_ERROR", error_record(exc))
            return _view(store, state, False)
        _model_call(store, state, provider, "analysis", analysis_context, accept_analysis)
        return _view(store, state, False)


def run_controller(directory, *, provider, port=None, timeout=5, device_factory=None):
    return _operate(directory, provider=provider, resume=False, port=port, timeout=timeout,
                    device_factory=device_factory)


def resume_controller(directory, *, provider, port=None, timeout=5, device_factory=None):
    return _operate(directory, provider=provider, resume=True, port=port, timeout=timeout,
                    device_factory=device_factory)
