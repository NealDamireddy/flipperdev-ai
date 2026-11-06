"""Exercise an installed supervisor with real reasoning and USB, including SIGKILL.

This external acceptance driver only starts the public CLI, observes its journal,
kills its own child at a declared wait, and invokes resume. It never authors or
approves a contract, operates USB, edits receipts, or performs recovery itself.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import time


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def barrier(directory):
    database = directory / "job" / "job.sqlite3"
    if not database.exists():
        return None
    try:
        with sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=.1) as conn:
            row = conn.execute(
                "SELECT id,event,report FROM events WHERE kind='attempt' AND number=1 ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if not row or row[1] != "step_started":
            return None
        report = json.loads(row[2])
        steps = report.get("steps", [])
        if (steps and steps[-1]["id"] == "supervisor_recovery_window"
                and steps[-1]["status"] == "STARTED"
                and steps[-1]["action"] == "wait"):
            return {"event_id": row[0], "event": row[1], "step": steps[-1],
                    "report_sha256": hashlib.sha256(row[2].encode()).hexdigest()}
    except (sqlite3.Error, ValueError, KeyError):
        return None
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--objective", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--codex", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", required=True)
    parser.add_argument("--mode", choices=("normal", "interruption", "both"), default="both")
    parser.add_argument("--timeout", type=float, default=900)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 1800:
        parser.error("timeout must be 1..1800 seconds")
    evidence = args.evidence_dir.resolve()
    evidence.mkdir(parents=True, exist_ok=False)
    # The provider uses the existing signed-in CLI; do not inherit API billing or
    # development import paths into the installed-package acceptance process.
    env = {k: v for k, v in os.environ.items() if not k.startswith("CODEX_")
           and "API_KEY" not in k and k not in ("PYTHONPATH", "PYTHONHOME")}
    cli = str(args.cli.resolve())
    commands = []

    def invoke(label, argv, *, kill_at=None):
        command = [cli, *argv]
        record = {"label": label, "command": command, "started_ns": time.time_ns()}
        commands.append(record)
        write(evidence / "commands.json", commands)
        with (evidence / (label + ".json")).open("wb") as out, (evidence / (label + ".stderr")).open("wb") as err:
            child = subprocess.Popen(command, cwd=evidence, env=env, stdout=out,
                                     stderr=err, start_new_session=True)
            deadline = time.monotonic() + args.timeout
            record["pid"] = child.pid
            receipt = None
            while child.poll() is None:
                if kill_at is not None:
                    receipt = barrier(kill_at)
                    if receipt is not None:
                        # At this wait the app is open but no wire transaction is
                        # active. Only this test's subprocess is signaled.
                        child.send_signal(signal.SIGKILL)
                        record["injected_signal"] = "SIGKILL"
                        record["barrier"] = receipt
                        break
                if time.monotonic() >= deadline:
                    os.killpg(child.pid, signal.SIGTERM)
                    record["timed_out"] = True
                    break
                time.sleep(.025 if kill_at else .1)
            try:
                code = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                code = child.wait(timeout=10)
            record.update(returncode=code, finished_ns=time.time_ns())
            write(evidence / "commands.json", commands)
        expected = -signal.SIGKILL if kill_at else 0
        if code != expected or (kill_at is not None and receipt is None):
            raise RuntimeError(f"{label}: unexpected exit {code}; see retained evidence")
        print(json.dumps({"label": label, "returncode": code}), flush=True)

    modes = ("normal", "interruption") if args.mode == "both" else (args.mode,)
    for mode in modes:
        directory = evidence / mode
        invoke(mode + "-create", ["supervisor-create", str(args.objective.resolve()),
                                  "--supervisor-dir", str(directory)])
        common = [str(directory), "--codex", args.codex, "--model", args.model, "--port", args.port]
        invoke(mode + "-run", ["supervisor-run", *common],
               kill_at=directory if mode == "interruption" else None)
        if mode == "interruption":
            invoke(mode + "-resume", ["supervisor-resume", *common])
        invoke(mode + "-status", ["supervisor-status", str(directory)])
    write(evidence / "driver.json", {
        "status": "COMPLETED", "modes": list(modes),
        "driver_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "objective_sha256": hashlib.sha256(args.objective.read_bytes()).hexdigest(),
        "note": "CLI exit checks only; inspect supervisor, job and independent review evidence for acceptance.",
    })


if __name__ == "__main__":
    main()
