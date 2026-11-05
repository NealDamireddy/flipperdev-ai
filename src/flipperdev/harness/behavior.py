"""Trusted, external behavioral drivers executed against immutable source copies."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import resource
import subprocess
import sys
import tempfile

from pydantic import BaseModel, ConfigDict, Field


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


class BehaviorSuite(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    driver: Path
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    required_checks: list[str] = Field(min_length=1)
    timeout_seconds: int = Field(default=30, ge=1, le=300)

    def validate_location(self, workspace: Path) -> Path:
        driver = self.driver.resolve(strict=True)
        if driver.is_relative_to(workspace.resolve()):
            raise ValueError("Behavior driver must live outside the model workspace")
        if driver.suffix != ".py" or digest(driver.read_bytes()) != self.sha256:
            raise ValueError("Behavior driver identity mismatch")
        if len(set(self.required_checks)) != len(self.required_checks):
            raise ValueError("Behavior check names must be unique")
        return driver


def run_behavior(executor, suite: BehaviorSuite) -> dict:
    """Drivers are trusted test programs, never authored/selected by model tools.

    The driver receives --workspace SNAPSHOT and prints one JSON object with
    passed and nonempty checks [{name, passed}]. Only declared checks can satisfy
    acceptance. Source edits made by a driver invalidate the result.
    """
    identity = executor.sdk_identity()
    driver = suite.validate_location(executor.sandbox.workspace_root)
    with tempfile.TemporaryDirectory(prefix="flipper-behavior-") as directory:
        root = Path(directory)
        snapshot = root / "source"
        snapshot.mkdir()
        before = executor._copy_build_inputs(snapshot)
        source_digest = digest(json.dumps(before, sort_keys=True).encode())
        key = digest(json.dumps([before, identity, suite.model_dump(mode="json")], sort_keys=True).encode())
        cached = getattr(executor, "behavior_cache", {}).get(key)
        if cached is not None:
            return dict(cached, cached=True)
        # Freeze the validated driver bytes as well as the application sources.
        frozen_driver = root / "driver.py"
        frozen_driver.write_bytes(driver.read_bytes())
        if digest(frozen_driver.read_bytes()) != suite.sha256:
            raise ValueError("Behavior driver changed during snapshot")
        command = [sys.executable, "-I", str(frozen_driver), "--workspace", str(snapshot)]
        isolation = "source_copy+sanitized_environment+process_group_timeout"
        if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():
            command = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)", *command]
            isolation += "+no_network"
        env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(root), "TMPDIR": str(root), "LANG": "C.UTF-8"}
        timed_out = False
        def limits():
            resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024, 8 * 1024 * 1024))
            resource.setrlimit(resource.RLIMIT_CPU, (suite.timeout_seconds, suite.timeout_seconds))

        with (root / "stdout").open("w+b") as stdout, (root / "stderr").open("w+b") as stderr:
            proc = subprocess.Popen(command, cwd=root, env=env, stdout=stdout, stderr=stderr, start_new_session=True, preexec_fn=limits)
            try:
                proc.wait(timeout=suite.timeout_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                # Also terminate descendants left behind after a driver exits.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
            stdout.seek(0); raw = stdout.read(65537)
            stderr.seek(0); errors = stderr.read(8192).decode(errors="replace")
        after = {str(f.relative_to(snapshot)): digest(f.read_bytes()) for f in snapshot.rglob("*") if f.is_file() and not f.is_symlink()}
        unchanged = before == after and not any(f.is_symlink() for f in snapshot.rglob("*"))
        current = executor._copy_build_inputs(root / "current")
        fresh = before == current and identity == executor.sdk_identity() and digest(driver.read_bytes()) == suite.sha256
        try:
            report = json.loads(raw) if len(raw) <= 65536 else {}
            checks = report.get("checks", [])
            valid = isinstance(checks, list) and bool(checks) and all(isinstance(c, dict) and isinstance(c.get("name"), str) and type(c.get("passed")) is bool for c in checks)
            names = [c['name'] for c in checks] if valid else []
            passed = valid and len(names) == len(set(names)) and set(suite.required_checks) <= set(names) and all(c['passed'] for c in checks) and report.get('passed') is True
        except (ValueError, AttributeError, TypeError):
            report = {}; passed = False
        result = {"passed": bool(passed and proc.returncode == 0 and not timed_out and unchanged and fresh), "scope": "host_behavior", "source_snapshot_sha256": source_digest, "driver_sha256": suite.sha256, "sdk_identity": identity, "source_unchanged": unchanged, "current_source_matches": fresh, "returncode": proc.returncode, "timed_out": timed_out, "report": report, "stderr": errors, "isolation": isolation, "cached": False}
        executor.behavior_cache[key] = result
        return result
