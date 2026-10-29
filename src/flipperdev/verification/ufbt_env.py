"""Deterministic, version-pinned uFBT SDK and build verification environment (Milestone 1, AC 1.4).

This module manages a workspace-local uFBT state directory (``.ufbt/``) pinned to the exact
Momentum SDK artifact and SHA-256 hash declared in ``configs/firmware_pin.yaml``.

Once bootstrapped, ``compile_app()`` runs ``ufbt`` completely offline inside an isolated
working directory (compatible with the standard sandbox) and parses ``arm-none-eabi-gcc``
diagnostics into structured :class:`CompilerDiagnostic` objects.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from zipfile import ZipFile

from flipperdev.config import PROJECT_ROOT, FirmwarePin, SdkPin, load_firmware_pin

DEFAULT_UFBT_STATE_DIR = PROJECT_ROOT / ".ufbt"
REFERENCE_EXAMPLE_REL_PATH = "applications/examples/example_view_dispatcher"

# Matches standard GCC diagnostic lines:
#   /path/to/file.c:42:13: error: implicit declaration of function 'foo' [-Werror=implicit-function-declaration]
GCC_DIAGNOSTIC_RE = re.compile(
    r"^(?P<file>[^\s:][^:]*):(?P<line>\d+):(?:(?P<col>\d+):)?\s*"
    r"(?P<severity>fatal error|error|warning|note):\s*(?P<message>.+?)"
    r"(?:\s*\[(?P<flag>-W[^\]]+)\])?$"
)


@dataclass(frozen=True)
class CompilerDiagnostic:
    file: str
    line: int
    column: int | None
    severity: str
    message: str
    warning_flag: str | None = None


@dataclass(frozen=True)
class UfbtBuildResult:
    success: bool
    returncode: int
    app_dir: str
    fap_paths: list[str]
    fap_sizes: dict[str, int]
    diagnostics: list[CompilerDiagnostic] = field(default_factory=list)
    stdout: str = ""
    stderr: str = ""

    @property
    def errors(self) -> list[CompilerDiagnostic]:
        return [d for d in self.diagnostics if d.severity in ("error", "fatal error")]


def parse_gcc_diagnostics(output: str) -> list[CompilerDiagnostic]:
    """Extract structured GCC diagnostics from combined stdout/stderr."""
    diagnostics: list[CompilerDiagnostic] = []
    for raw_line in output.splitlines():
        m = GCC_DIAGNOSTIC_RE.match(raw_line.strip())
        if not m:
            continue
        diagnostics.append(
            CompilerDiagnostic(
                file=m.group("file"),
                line=int(m.group("line")),
                column=int(m.group("col")) if m.group("col") else None,
                severity=m.group("severity"),
                message=m.group("message").strip(),
                warning_flag=m.group("flag"),
            )
        )
    return diagnostics


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_sdk_deployed(state_dir: Path = DEFAULT_UFBT_STATE_DIR, sdk_pin: SdkPin | None = None) -> bool:
    """Return True if the pinned Momentum SDK is extracted and matches the expected SHA-256."""
    sdk_pin = sdk_pin or load_firmware_pin().momentum.sdk
    assert sdk_pin is not None
    state_file = state_dir / "current" / "ufbt_state.json"
    script_root = state_dir / "current" / "scripts" / "ufbt"
    if not state_file.is_file() or not script_root.is_dir():
        return False
    try:
        meta = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return meta.get("sdk_sha256") == sdk_pin.sha256 and meta.get("hw_target") == sdk_pin.hw_target


def ensure_pinned_sdk(
    state_dir: Path = DEFAULT_UFBT_STATE_DIR,
    pin: FirmwarePin | None = None,
    force: bool = False,
) -> Path:
    """Ensure the pinned Momentum SDK zip is downloaded, SHA-256 verified, and deployed."""
    pin = pin or load_firmware_pin()
    sdk_pin = pin.momentum.sdk
    if sdk_pin is None:
        raise RuntimeError("Momentum SDK pin is missing in configs/firmware_pin.yaml")

    if not force and is_sdk_deployed(state_dir, sdk_pin):
        return state_dir / "current"

    download_dir = state_dir / "download"
    download_dir.mkdir(parents=True, exist_ok=True)
    zip_name = Path(sdk_pin.url).name
    zip_path = download_dir / zip_name

    if not zip_path.is_file() or sha256_file(zip_path) != sdk_pin.sha256:
        req = urllib.request.Request(sdk_pin.url, headers={"User-Agent": "FlipperDev-AI/0.1"})
        with urllib.request.urlopen(req, timeout=120) as resp, zip_path.open("wb") as out_fh:
            shutil.copyfileobj(resp, out_fh)

    actual_sha = sha256_file(zip_path)
    if actual_sha != sdk_pin.sha256:
        zip_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"SHA-256 mismatch for {sdk_pin.url}: expected {sdk_pin.sha256}, got {actual_sha}"
        )

    current_dir = state_dir / "current"
    shutil.rmtree(current_dir, ignore_errors=True)
    current_dir.mkdir(parents=True, exist_ok=True)
    with ZipFile(zip_path, "r") as zf:
        zf.extractall(current_dir)

    state_payload = {
        "hw_target": sdk_pin.hw_target,
        "mode": "local",
        "file_path": str(zip_path.resolve()),
        "version": pin.momentum.git_commit[:8],
        "git_commit": pin.momentum.git_commit,
        "sdk_sha256": sdk_pin.sha256,
    }
    (current_dir / "ufbt_state.json").write_text(json.dumps(state_payload, indent=2) + "\n", encoding="utf-8")
    return current_dir


def ufbt_executable() -> Path:
    """Locate the ``ufbt`` entrypoint in the active virtual environment."""
    # Do not call .resolve() on sys.executable because virtualenv python is a symlink
    # to the base interpreter in .uv-python/.
    candidate = Path(sys.executable).parent / "ufbt"
    if candidate.is_file():
        return candidate
    venv_candidate = PROJECT_ROOT / ".venv" / "bin" / "ufbt"
    if venv_candidate.is_file():
        return venv_candidate
    found = shutil.which("ufbt")
    if found:
        return Path(found)
    raise FileNotFoundError("ufbt executable not found in virtualenv or PATH")


def compile_app(
    app_dir: Path,
    state_dir: Path = DEFAULT_UFBT_STATE_DIR,
    extra_args: list[str] | None = None,
    timeout_sec: int = 180,
) -> UfbtBuildResult:
    """Compile a Flipper application directory using the pinned workspace ``.ufbt`` state."""
    app_dir = app_dir.resolve()
    state_dir = state_dir.resolve()
    env = os.environ.copy()
    env["UFBT_HOME"] = str(state_dir)
    env["UFBT_STATE_DIR"] = str(state_dir)
    env["FBT_TOOLCHAIN_PATH"] = str(state_dir)

    cmd = [str(ufbt_executable()), *(extra_args or [])]
    proc = subprocess.run(
        cmd,
        cwd=str(app_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_sec,
        check=False,
    )

    # Search for built .fap binaries in standard ufbt output locations (dist/ or build/).
    faps = sorted(app_dir.rglob("*.fap"))
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    return UfbtBuildResult(
        success=(proc.returncode == 0 and len(faps) > 0),
        returncode=proc.returncode,
        app_dir=str(app_dir),
        fap_paths=[str(p.relative_to(app_dir)) for p in faps],
        fap_sizes={str(p.relative_to(app_dir)): p.stat().st_size for p in faps},
        diagnostics=parse_gcc_diagnostics(combined),
        stdout=proc.stdout,
        stderr=proc.stderr,
    )


def run_reference_smoke_build(
    state_dir: Path = DEFAULT_UFBT_STATE_DIR,
    example_rel_path: str = REFERENCE_EXAMPLE_REL_PATH,
) -> UfbtBuildResult:
    """Copy a reference Momentum example into an isolated temp workspace and compile it."""
    pin = load_firmware_pin()
    ensure_pinned_sdk(state_dir=state_dir, pin=pin)
    src_dir = pin.momentum.resolve_path(PROJECT_ROOT) / example_rel_path
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Reference example directory not found: {src_dir}")

    with tempfile.TemporaryDirectory(prefix="flipperdev_ufbt_smoke_") as tmp:
        work_app = Path(tmp) / Path(example_rel_path).name
        shutil.copytree(src_dir, work_app)
        return compile_app(work_app, state_dir=state_dir)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Bootstrap pinned Momentum uFBT SDK and compile a reference example app.")
    ap.add_argument("--state-dir", type=Path, default=DEFAULT_UFBT_STATE_DIR)
    ap.add_argument("--example", type=str, default=REFERENCE_EXAMPLE_REL_PATH)
    args = ap.parse_args(argv)

    result = run_reference_smoke_build(state_dir=args.state_dir, example_rel_path=args.example)
    if result.stdout.strip():
        print(result.stdout.strip())
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    print(
        json.dumps(
            {
                "success": result.success,
                "returncode": result.returncode,
                "fap_paths": result.fap_paths,
                "fap_sizes": result.fap_sizes,
                "error_count": len(result.errors),
            },
            indent=2,
        )
    )
    return 0 if result.success else 1


if __name__ == "__main__":
    sys.exit(main())
