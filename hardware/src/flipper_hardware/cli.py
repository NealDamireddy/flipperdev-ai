"""JSON command line interface for agents and interactive callers."""

import argparse
import json
import os
from pathlib import Path

from .build import build_app
from .capabilities import catalog
from .policy import policy_catalog
from .controller import controller_status, create_controller, resume_controller, run_controller
from .device import Device
from .jobs import create_job, job_status, recover_job, resume_job, run_job
from .reasoning import DEFAULT_MODEL
from .runner import (
    COMMANDS, KEYS, KINDS, LOG_LEVELS, _app_path, _fap_path, _number,
    error_record, file_record, finish_evidence, prepare_evidence, require_ok, run_case, stamp,
)
from .supervisor import create_supervisor, resume_supervisor, run_supervisor, supervisor_status
from .transport import discover_devices
from .verification import validate_spec, verify


class JsonParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _reasoning_provider(args):
    from .reasoning import ChatEndpointProvider, CodexProvider
    if args.provider == "chat-endpoint":
        return ChatEndpointProvider(args.base_url, model=args.model or "flipper-tuned",
                                    api_key=os.environ.get("FLIPPER_MODEL_API_KEY"))
    return CodexProvider(executable=args.codex, model=args.model or DEFAULT_MODEL)


def _parser():
    parser = JsonParser(prog="flipper-hw")
    sub = parser.add_subparsers(dest="operation", required=True)
    sub.add_parser("policies", help="list fixed required acceptance checks and app contract roles")
    sub.add_parser("capabilities", help="list versioned capability policies and required bindings")
    sub.add_parser("discover", help="list eligible USB serial ports without claiming them")
    for name in ("probe", "command", "logs", "screenshot", "press", "install", "launch", "run-case"):
        operation = sub.add_parser(name)
        operation.add_argument("--port")
        operation.add_argument("--timeout", type=float, default=5)
        operation.add_argument("--evidence-dir", type=Path, required=True)
        if name == "command":
            operation.add_argument("name", choices=COMMANDS)
        elif name == "logs":
            operation.add_argument("--seconds", type=float, default=3)
            operation.add_argument("--level", choices=LOG_LEVELS, default="default")
        elif name == "press":
            operation.add_argument("key", choices=KEYS)
            operation.add_argument("--kind", choices=KINDS, default="short")
        elif name == "install":
            operation.add_argument("local", type=Path)
            operation.add_argument("remote")
        elif name == "launch":
            operation.add_argument("remote")
        elif name == "run-case":
            operation.add_argument("case", type=Path)
    build = sub.add_parser("build")
    build.add_argument("--project", type=Path, required=True)
    build.add_argument("--ufbt", type=Path, required=True)
    build.add_argument("--sdk-dir", type=Path, required=True)
    build.add_argument("--evidence-dir", type=Path, required=True)
    build.add_argument("--timeout", type=float, default=120)
    contract_validation = sub.add_parser("contract-validate", help="validate capability semantics offline; navigation may be unbound")
    contract_validation.add_argument("contract", type=Path)
    compilation = sub.add_parser("contract-compile", help="compile fixed capability checks offline")
    compilation.add_argument("contract", type=Path)
    compilation.add_argument("--output", type=Path, required=True)
    validation = sub.add_parser("validate", help="validate a verification specification without hardware")
    validation.add_argument("spec", type=Path)
    verification = sub.add_parser("verify", help="build or stage, test and clean up one app")
    verification.add_argument("spec", type=Path)
    verification.add_argument("--evidence-dir", type=Path, required=True)
    verification.add_argument("--port")
    verification.add_argument("--timeout", type=float, default=5)
    verification.add_argument("--ufbt", type=Path)
    verification.add_argument("--sdk-dir", type=Path)
    verification.add_argument("--build-timeout", type=float, default=120)
    create = sub.add_parser("job-create", help="freeze a verification specification and FAP without hardware")
    create.add_argument("spec", type=Path)
    create.add_argument("--job-dir", type=Path, required=True)
    create.add_argument("--ufbt", type=Path)
    create.add_argument("--sdk-dir", type=Path)
    create.add_argument("--build-timeout", type=float, default=120)
    create.add_argument("--max-attempts", type=int, default=3)
    create.add_argument("--max-recoveries", type=int, default=5)
    status = sub.add_parser("job-status", help="read the durable state of a verification job")
    status.add_argument("job_dir", type=Path)
    for name, help_text in (
        ("job-run", "start one fresh verification attempt"),
        ("job-recover", "reconcile an interrupted attempt without rerunning the case"),
        ("job-resume", "recover the prior attempt and start a fresh one when eligible"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("job_dir", type=Path)
        command.add_argument("--port")
        command.add_argument("--timeout", type=float, default=5)
    controller_create = sub.add_parser("controller-create", help="freeze a controller objective and baseline")
    controller_create.add_argument("objective", type=Path)
    controller_create.add_argument("--controller-dir", type=Path, required=True)
    controller_create.add_argument("--ufbt", type=Path)
    controller_create.add_argument("--sdk-dir", type=Path)
    controller_create.add_argument("--build-timeout", type=float, default=120)
    controller_status_command = sub.add_parser("controller-status", help="read the durable controller state")
    controller_status_command.add_argument("controller_dir", type=Path)
    for name, help_text in (
        ("controller-run", "propose, verify and analyze a controller objective"),
        ("controller-resume", "continue an interrupted controller and recover its durable job"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("controller_dir", type=Path)
        command.add_argument("--provider", choices=("codex", "chat-endpoint"), default="codex")
        command.add_argument("--base-url", default="http://127.0.0.1:8766/v1")
        command.add_argument("--codex", default="codex", help="Codex CLI executable")
        command.add_argument("--model", help="Model identifier; defaults to flipper-tuned for chat-endpoint")
        command.add_argument("--port")
        command.add_argument("--timeout", type=float, default=5, help="timeout for individual device operations")
    supervisor_create = sub.add_parser("supervisor-create", help="freeze an objective for autonomous contract authoring and review")
    supervisor_create.add_argument("objective", type=Path)
    supervisor_create.add_argument("--supervisor-dir", type=Path, required=True)
    supervisor_create.add_argument("--ufbt", type=Path)
    supervisor_create.add_argument("--sdk-dir", type=Path)
    supervisor_create.add_argument("--build-timeout", type=float, default=120)
    supervisor_status_command = sub.add_parser("supervisor-status", help="inspect durable autonomous supervisor state")
    supervisor_status_command.add_argument("supervisor_dir", type=Path)
    for name, help_text in (
        ("supervisor-run", "author, review, execute and independently review evidence"),
        ("supervisor-resume", "resume roles and automatically recover an interrupted hardware job"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("supervisor_dir", type=Path)
        command.add_argument("--provider", choices=("codex", "chat-endpoint"), default="codex")
        command.add_argument("--base-url", default="http://127.0.0.1:8766/v1")
        command.add_argument("--codex", default="codex", help="Codex CLI executable")
        command.add_argument("--model", help="Model identifier; defaults to flipper-tuned for chat-endpoint")
        command.add_argument("--port")
        command.add_argument("--timeout", type=float, default=5)
    return parser


def _device_operation(args):
    name = args.operation
    _number(args.timeout, 0.1, 60, "timeout")
    if name in ("install", "launch"):
        _app_path(args.remote)
    if name == "install":
        _fap_path(args.local)
    if name == "logs":
        _number(args.seconds, 0.1, 30, "log duration")
    directory = prepare_evidence(args.evidence_dir)
    report = {"status": "ERROR", "operation": name, "started": stamp()}
    session = None
    try:
        session = Device(args.port, directory, timeout=args.timeout)
        with session as device:
            if name == "probe":
                result = device.probe()
            elif name == "command":
                result = device.command(args.name)
            elif name == "logs":
                result = device.capture_logs(args.seconds, args.level)
            elif name == "screenshot":
                result = device.screenshot(directory / "screen.png")
            elif name == "press":
                result = device.press(args.key, args.kind)
            elif name == "install":
                result = device.install(args.local.resolve(), args.remote)
            else:
                result = device.launch(args.remote)
            report["result"] = result
            require_ok(result)
        report["status"] = "OK"
    except Exception as exc:
        report["error"] = error_record(exc)
    except KeyboardInterrupt:
        report["error"] = {"code": "cancelled", "message": "operation interrupted"}
    finally:
        if session is not None:
            report["session_events"] = list(getattr(session, "session_events", ()))
            report["cleanup_errors"] = list(getattr(session, "cleanup_errors", ()))
            if report["cleanup_errors"]:
                report["status"] = "ERROR"
        report["finished"] = stamp()
        report["artifacts"] = [
            file_record(path, directory) for path in sorted(directory.rglob("*"))
            if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(directory)
        ]
        finish_evidence(directory / "operation.json", report)
    return report


def main(argv=None):
    try:
        args = _parser().parse_args(argv)
        if args.operation == "policies":
            result = policy_catalog()
        elif args.operation == "capabilities":
            result = catalog()
        elif args.operation in ("contract-validate", "contract-compile"):
            from .capability_contract import load_contract, required_ids
            from .capability_compile import compile_contract, contract_hash
            contract = load_contract(args.contract)
            result = {"status": "OK", "profile": contract["profile"],
                      "contract_hash": contract_hash(contract), "required_checks": required_ids(contract)}
            if args.operation == "contract-compile":
                import os
                from .verification import _parse_spec
                for key in ("artifact", "project"):
                    if key in contract["app"]:
                        source = (args.contract.resolve().parent / contract["app"][key]).resolve()
                        contract["app"][key] = os.path.relpath(source, args.output.parent.resolve())
                compiled = compile_contract(contract)
                raw = (json.dumps(compiled, indent=2) + "\n").encode()
                _parse_spec(raw, args.output.parent.resolve())
                with args.output.open("xb") as stream:
                    stream.write(raw)
                result.update(output=str(args.output), contract_hash=contract_hash(contract))
        elif args.operation == "discover":
            result = {"status": "OK", "devices": discover_devices()}
        elif args.operation == "run-case":
            result = run_case(args.case, args.evidence_dir, port=args.port, timeout=args.timeout)
        elif args.operation == "validate":
            result = validate_spec(args.spec)
        elif args.operation == "verify":
            result = verify(
                args.spec, args.evidence_dir, port=args.port, timeout=args.timeout,
                ufbt=args.ufbt, sdk_dir=args.sdk_dir, build_timeout=args.build_timeout,
            )
        elif args.operation == "job-create":
            result = create_job(args.spec, args.job_dir, ufbt=args.ufbt, sdk_dir=args.sdk_dir,
                                build_timeout=args.build_timeout, max_attempts=args.max_attempts,
                                max_recoveries=args.max_recoveries)
        elif args.operation == "job-status":
            result = job_status(args.job_dir)
        elif args.operation in ("job-run", "job-recover", "job-resume"):
            job_operation = {"job-run": run_job, "job-recover": recover_job, "job-resume": resume_job}
            result = job_operation[args.operation](args.job_dir, port=args.port, timeout=args.timeout)
        elif args.operation == "controller-create":
            result = create_controller(args.objective, args.controller_dir, ufbt=args.ufbt, sdk_dir=args.sdk_dir,
                                       build_timeout=args.build_timeout)
        elif args.operation == "controller-status":
            result = controller_status(args.controller_dir)
        elif args.operation in ("controller-run", "controller-resume"):
            operation = resume_controller if args.operation == "controller-resume" else run_controller
            result = operation(args.controller_dir, provider=_reasoning_provider(args),
                               port=args.port, timeout=args.timeout)
        elif args.operation == "supervisor-create":
            result = create_supervisor(args.objective, args.supervisor_dir, ufbt=args.ufbt, sdk_dir=args.sdk_dir,
                                       build_timeout=args.build_timeout)
        elif args.operation == "supervisor-status":
            result = supervisor_status(args.supervisor_dir)
        elif args.operation in ("supervisor-run", "supervisor-resume"):
            operation = resume_supervisor if args.operation == "supervisor-resume" else run_supervisor
            result = operation(args.supervisor_dir, provider=_reasoning_provider(args),
                               port=args.port, timeout=args.timeout)
        elif args.operation == "build":
            result = build_app(args.project, args.ufbt, args.sdk_dir, args.evidence_dir, timeout=args.timeout)
        else:
            result = _device_operation(args)
    except Exception as exc:
        result = {"status": "ERROR", "error": error_record(exc)}
    print(json.dumps(result, allow_nan=False))
    return {"OK": 0, "BUILT": 0, "PASS": 0, "FAIL": 1, "ERROR": 2, "OBSERVATION": 3}[result["status"]]
