"""Build a staged Flipper app with an explicitly provisioned uFBT installation."""

import json
import os
import platform
import re
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

from .errors import HarnessError
from .runner import _number, error_record, file_record, finish_evidence, prepare_evidence, stamp, write_json


def _source_snapshot(project, staged):
    sources = []
    for root, folders, files in os.walk(project):
        folders[:] = sorted(
            name for name in folders
            if not name.startswith(".") and name not in ("build", "dist", "__pycache__")
        )
        root = Path(root)
        if any((root / folder).is_symlink() for folder in folders):
            raise ValueError("source directory symlinks are unsupported")
        for name in sorted(files):
            if name.startswith(".") or Path(name).suffix in (".fap", ".elf", ".o", ".pyc"):
                continue
            source = root / name
            if source.is_symlink() or not source.is_file():
                raise ValueError(f"source must be a regular file: {source}")
            target = staged / source.relative_to(project)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            sources.append(file_record(target, staged))
    if not (staged / "application.fam").is_file():
        raise ValueError("project must contain application.fam")
    return sorted(sources, key=lambda record: record["path"])


def _local_sdk(sdk_home):
    sdk = sdk_home / "current"
    for relative in ("ufbt_state.json", "components.json", "scripts/ufbt/SConstruct"):
        if not (sdk / relative).is_file():
            raise ValueError(f"explicit uFBT SDK is missing current/{relative}")
    system = platform.system()
    if system not in ("Darwin", "Linux"):
        raise ValueError("the isolated uFBT build currently supports macOS and Linux")
    toolchain = sdk_home / "toolchain" / f"{platform.machine()}-{system.lower()}"
    for executable in ("python3", "arm-none-eabi-gcc"):
        path = toolchain / "bin" / executable
        if not path.is_file() or not os.access(path, os.X_OK):
            raise ValueError(f"explicit uFBT toolchain executable is missing: {path}")
    return sdk, toolchain


def _invoke(command, cwd, env, log, timeout):
    with log.open("wb") as stream:
        with subprocess.Popen(
            command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=stream, stderr=subprocess.STDOUT, start_new_session=True,
        ) as process:
            try:
                return process.wait(timeout=timeout)
            except BaseException as exc:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                if isinstance(exc, subprocess.TimeoutExpired):
                    raise HarnessError("build_timeout", f"uFBT exceeded {timeout} seconds") from exc
                raise


def build_app(project, ufbt, sdk_dir, evidence_dir, *, timeout=120):
    """Compile one FAP and write its source, SDK, compiler log and artifact receipt."""
    project, ufbt, sdk_dir = (Path(path).resolve() for path in (project, ufbt, sdk_dir))
    evidence_dir = prepare_evidence(evidence_dir)
    report = {"status": "ERROR", "verification": "not_run", "started": stamp()}
    log = evidence_dir / "build.log"
    try:
        _number(timeout, 0.1, 600, "build timeout")
        if not project.is_dir() or evidence_dir.is_relative_to(project):
            raise ValueError("project must be a directory with evidence stored outside it")
        if not ufbt.is_file() or not os.access(ufbt, os.X_OK):
            raise ValueError("uFBT must be an explicit executable path")
        sdk, toolchain = _local_sdk(sdk_dir)
        components = json.loads((sdk / "components.json").read_text(encoding="utf-8"))
        api_manifests = sorted((sdk / "sdk_headers").rglob("api_symbols.csv"))
        report["sdk"] = {
            "home": str(sdk_dir),
            "metadata": components.get("meta"),
            "api_manifests": [file_record(path, sdk) for path in api_manifests],
            "state": file_record(sdk / "ufbt_state.json", sdk),
            "components": file_record(sdk / "components.json", sdk),
            "compiler": file_record(toolchain / "bin" / "arm-none-eabi-gcc", toolchain),
        }
        with tempfile.TemporaryDirectory(prefix="flipper-hw-build-") as work:
            work = Path(work).resolve()
            staged = work / "app"
            staged.mkdir()
            state = work / "ufbt"
            state.mkdir()
            (state / "current").symlink_to(sdk, target_is_directory=True)
            sources = _source_snapshot(project, staged)
            manifest = evidence_dir / "sources.json"
            write_json(manifest, sources)
            report["source"] = {"project": str(project), **file_record(manifest, evidence_dir)}
            command = [str(ufbt)]
            report["command"] = command
            env = {
                key: os.environ[key] for key in ("HOME", "PATH", "LANG", "LC_ALL", "TMPDIR")
                if key in os.environ
            }
            env.update(
                UFBT_HOME=str(state),
                FBT_NOENV="1",
                PYTHONNOUSERSITE="1",
                PYTHONDONTWRITEBYTECODE="1",
                PATH=str(toolchain / "bin") + os.pathsep + os.defpath,
            )
            report["returncode"] = _invoke(command, staged, env, log, timeout)
            if report["returncode"]:
                raise HarnessError("build_failed", f"uFBT exited with status {report['returncode']}")
            dist = staged / "dist"
            faps = list(dist.glob("*.fap")) if dist.resolve() == dist else []
            if len(faps) != 1 or faps[0].is_symlink() or not faps[0].is_file():
                raise HarnessError("build_artifact_missing", "uFBT did not produce exactly one new FAP")
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.fap", faps[0].name):
                raise HarnessError("build_artifact_invalid", "uFBT produced an invalid FAP name")
            with faps[0].open("rb") as stream:
                if stream.read(4) != b"\x7fELF" or faps[0].stat().st_size < 52:
                    raise HarnessError("build_artifact_invalid", "uFBT output is missing an ELF header")
            artifact = evidence_dir / faps[0].name
            shutil.copyfile(faps[0], artifact)
            report["fap"] = file_record(artifact, evidence_dir)
        report["status"] = "BUILT"
    except Exception as exc:
        report["error"] = error_record(exc)
    except KeyboardInterrupt:
        report["error"] = {"code": "cancelled", "message": "uFBT build interrupted"}
    finally:
        report["finished"] = stamp()
        if log.exists():
            report["log"] = file_record(log, evidence_dir)
        finish_evidence(evidence_dir / "build.json", report)
    return report
