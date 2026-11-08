"""Provider-neutral local workbench tools layered on the existing harness sandbox.

SDK reads use explicit paths relative to ``current/sdk_headers/f7_sdk``. They do
not guess compiler include spellings or search another checkout. Workspace edits
use WorkspaceSandbox; fresh compiled artifacts publish to the sibling evidence
directory. All tools produce the existing harness receipt type.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import platform
import re
import stat
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from flipperdev.config import load_firmware_pin
from flipperdev.harness.model_contract import NormalizedToolCall, NormalizedToolResult, ToolSpec
from flipperdev.harness.sandbox_tools import (
    MAX_FILE_BYTES,
    CompileWithUfbtArgs,
    FileMutationRecord,
    HarnessToolExecutor,
    PermissionStatus,
    SandboxViolationError,
    ToolExecutionReceipt,
    WorkspaceSandbox,
    run_isolated_ufbt_build,
)
from flipperdev.harness.resource_diagnostics import analyze_workspace_resources
from flipperdev.verification.ufbt_env import ufbt_executable
from flipperdev.verification.build_profiles import DEFAULT_PROFILE, OFFICIAL_PROFILE, profile_spec, validate_official_sdk, require_artifact_profile, prepare_official_build_state

MAX_SDK_HEADER_BYTES = 2 * 1024 * 1024
MAX_SDK_SLICE_BYTES = 64 * 1024
MAX_BUILD_INPUT_BYTES = 64 * 1024 * 1024
_MANIFEST_FIELDS = frozenset({
    "appid", "name", "apptype", "entry_point", "stack_size", "fap_version",
    "fap_category", "fap_description", "fap_author", "fap_weburl", "sources",
    "fap_icon", "fap_icon_assets", "fap_icon_assets_symbol", "fap_file_assets",
})
_PATH_FIELDS = frozenset({"fap_icon", "fap_icon_assets", "fap_file_assets"})
_C_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


class ScaffoldApplicationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    app_id: str = Field(min_length=1, max_length=48, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    name: str = Field(min_length=1, max_length=64)
    template: Literal["minimal"] = "minimal"

    @field_validator("name")
    @classmethod
    def readable_name(cls, value: str) -> str:
        if not value.strip() or any(unicodedata.category(c).startswith("C") for c in value):
            raise ValueError("Application name must contain visible text and no control characters")
        return value


class ReadSdkHeaderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    include_path: str = Field(
        min_length=1, max_length=256,
        description="Exact path relative to SDK f7_sdk root, e.g. 'lib/toolbox/compress.h', 'furi/furi.h', or 'furi/core/event_flag.h'; not a compiler include-root search.",
    )
    start_line: int = Field(default=1, ge=1, le=1_000_000)
    max_lines: int = Field(default=200, ge=1, le=400)


class PatchFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rel_path: str = Field(min_length=1, max_length=256)
    expected_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    old_text: str = Field(min_length=1, max_length=MAX_FILE_BYTES)
    new_text: str = Field(max_length=MAX_FILE_BYTES, description="Replacement text; empty string deletes the unique old_text occurrence.")


class WorkbenchOperationError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(detail)


_SCHEMAS: dict[str, type[BaseModel]] = {
    "scaffold_application": ScaffoldApplicationArgs,
    "read_sdk_header": ReadSdkHeaderArgs,
    "patch_file": PatchFileArgs,
    "compile_with_ufbt": CompileWithUfbtArgs,
}
_DESCRIPTIONS = {
    "scaffold_application": "Create minimal application.fam and main.c with entry point <app_id>_app. Refuse if either target already exists; never overwrite existing work.",
    "read_sdk_header": "Read a bounded line range from an actual installed pinned SDK header, returning full-file SHA-256 and provenance. Use exact f7_sdk-relative paths such as lib/toolbox/colors.h or furi/core/event_flag.h, not compiler include spellings.",
    "patch_file": "Replace exactly one occurrence of old_text in a workspace file, only if its current SHA-256 matches expected_sha256. Reject stale hashes, missing/multiple matches, empty old_text, and no-op edits; empty new_text permits deletion.",
    "compile_with_ufbt": "Validate a single literal external App manifest, build a temporary copy using the pinned local SDK, and publish new artifacts outside the source workspace. Reject executable manifests, custom build hooks/flags/libraries and symlink inputs. Preserve original files and dist/.",
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class WorkbenchToolExecutor(HarnessToolExecutor):
    """Keep inherited tools and add scaffolding, SDK reads and guarded patches."""

    def __init__(self, *args, build_profile=DEFAULT_PROFILE, expected_sdk_identity=None, **kwargs):
        profile_spec(build_profile)
        self.build_profile = build_profile
        self.expected_sdk_identity = expected_sdk_identity
        super().__init__(*args, **kwargs)

    @staticmethod
    def get_tool_specs(enable_rag: bool = True) -> list[ToolSpec]:
        return [
            *(spec for spec in HarnessToolExecutor.get_tool_specs(enable_rag=enable_rag) if spec.name != "compile_with_ufbt"),
            *(ToolSpec(name=name, description=_DESCRIPTIONS[name], parameters_json_schema=schema.model_json_schema())
              for name, schema in _SCHEMAS.items()),
        ]

    @staticmethod
    def _safe_manifest_path(value: Any, *, glob: bool = False) -> None:
        if not isinstance(value, str) or not value or len(value) > 256:
            raise WorkbenchOperationError("UNSAFE_MANIFEST", "Manifest paths must be bounded nonempty strings")
        pattern = r"[A-Za-z0-9_./*?\[\]-]+" if glob else r"[A-Za-z0-9_./-]+"
        path = Path(value)
        if (not re.fullmatch(pattern, value) or not path.parts or path.is_absolute() or ".." in path.parts
                or path.parts[0] in {"dist", ".git"}):
            raise WorkbenchOperationError("UNSAFE_MANIFEST", f"Unsafe manifest path: {value!r}")

    @staticmethod
    def _validate_manifest(text: str) -> dict[str, Any]:
        """A deliberately smaller language than fbt's executable manifests."""
        if len(text.encode("utf-8")) > MAX_FILE_BYTES:
            raise WorkbenchOperationError("UNSAFE_MANIFEST", "Manifest exceeds bounded input size")
        try:
            tree = ast.parse(text, filename="application.fam")
        except (SyntaxError, ValueError, RecursionError) as exc:
            raise WorkbenchOperationError("UNSAFE_MANIFEST", f"Invalid manifest syntax: {exc}") from exc
        if not (len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr)
                and isinstance(tree.body[0].value, ast.Call)):
            raise WorkbenchOperationError("UNSAFE_MANIFEST", "Manifest must contain exactly one App(...) declaration")
        call = tree.body[0].value
        if not (isinstance(call.func, ast.Name) and call.func.id == "App" and not call.args):
            raise WorkbenchOperationError("UNSAFE_MANIFEST", "Only keyword-only App(...) is permitted")
        values: dict[str, Any] = {}
        for keyword in call.keywords:
            if keyword.arg not in _MANIFEST_FIELDS or keyword.arg in values:
                raise WorkbenchOperationError("UNSAFE_MANIFEST", f"Unsupported or duplicate manifest field: {keyword.arg}")
            node = keyword.value
            if keyword.arg == "apptype":
                if not (isinstance(node, ast.Attribute) and node.attr == "EXTERNAL"
                        and isinstance(node.value, ast.Name) and node.value.id == "FlipperAppType"):
                    raise WorkbenchOperationError("UNSAFE_MANIFEST", "Only FlipperAppType.EXTERNAL is permitted")
                values[keyword.arg] = "EXTERNAL"
                continue
            if any(not isinstance(n, (ast.Constant, ast.List, ast.Tuple, ast.Load)) for n in ast.walk(node)):
                raise WorkbenchOperationError("UNSAFE_MANIFEST", "Manifest values must be literals; calls, arithmetic and attributes are prohibited")
            try:
                values[keyword.arg] = ast.literal_eval(node)
            except (ValueError, TypeError, RecursionError) as exc:
                raise WorkbenchOperationError("UNSAFE_MANIFEST", "Invalid manifest literal") from exc
        if not {"appid", "apptype", "entry_point"} <= values.keys():
            raise WorkbenchOperationError("UNSAFE_MANIFEST", "Manifest requires appid, apptype and entry_point")
        for key, value in values.items():
            if key in {"appid", "entry_point", "fap_icon_assets_symbol"}:
                if not isinstance(value, str) or len(value) > 64 or not _C_IDENTIFIER.fullmatch(value):
                    raise WorkbenchOperationError("UNSAFE_MANIFEST", f"Invalid C identifier in {key}")
            elif key == "stack_size":
                if type(value) is not int or not 1024 <= value <= 65536:
                    raise WorkbenchOperationError("UNSAFE_MANIFEST", "stack_size must be a literal integer from 1024 to 65536")
            elif key == "sources":
                if not isinstance(value, (list, tuple)) or not 1 <= len(value) <= 64:
                    raise WorkbenchOperationError("UNSAFE_MANIFEST", "sources must be a bounded nonempty literal sequence")
                for path in value:
                    WorkbenchToolExecutor._safe_manifest_path(path, glob=True)
            elif key in _PATH_FIELDS:
                if value is not None:
                    WorkbenchToolExecutor._safe_manifest_path(value)
            elif key == "fap_version":
                valid = (isinstance(value, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,3}", value)) or (
                    isinstance(value, (list, tuple)) and 1 <= len(value) <= 4
                    and all(type(v) is int and 0 <= v <= 65535 for v in value))
                if not valid:
                    raise WorkbenchOperationError("UNSAFE_MANIFEST", "Invalid literal fap_version")
            elif not isinstance(value, str) or len(value) > 512 or any(unicodedata.category(c).startswith("C") for c in value):
                raise WorkbenchOperationError("UNSAFE_MANIFEST", f"Invalid bounded text field: {key}")
        return values

    def _sdk_metadata(self) -> tuple[Path, Path, dict[str, Any], Any]:
        state_dir = Path(self.ufbt_state_dir)
        if state_dir.is_symlink():
            raise SandboxViolationError("SDK state directory must not be a symlink")
        state_dir = state_dir.resolve()
        for suffix in ["current", "current/ufbt_state.json", "current/sdk_headers", "current/sdk_headers/f7_sdk", "current/sdk_headers/sdk.opts"]:
            if (state_dir / suffix).is_symlink():
                raise SandboxViolationError(f"SDK deployment path must not be a symlink: {suffix}")
        state_path = state_dir / "current/ufbt_state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        pin = load_firmware_pin()
        sdk_pin = pin.momentum.sdk
        if self.build_profile == OFFICIAL_PROFILE:
            state = validate_official_sdk(state_dir, state)
            return state_dir, state_path, state, pin
        if not isinstance(state, dict) or sdk_pin is None or (
            state.get("git_commit") != pin.momentum.git_commit
            or state.get("sdk_sha256") != sdk_pin.sha256
            or state.get("hw_target") != sdk_pin.hw_target
        ):
            raise WorkbenchOperationError("SDK_PIN_MISMATCH", "Installed SDK metadata does not match the active firmware pin")
        return state_dir, state_path, state, pin

    def sdk_identity(self) -> dict[str, Any]:
        """Read-only environment identity; no downloads, installs or compiler execution."""
        state_dir, state_path, state, pin = self._sdk_metadata()
        root = state_dir / "current/sdk_headers/f7_sdk"
        opts = state_dir / "current/sdk_headers/sdk.opts"
        if not root.is_dir():
            raise FileNotFoundError("Pinned SDK headers are not installed")
        if not (state_dir / "current/scripts/ufbt/SConstruct").is_file():
            raise WorkbenchOperationError("COMPILER_NOT_READY", "Installed SDK build scripts are missing")
        ufbt = ufbt_executable()
        compiler = state_dir / "toolchain/current/bin/arm-none-eabi-gcc"
        if self.build_profile == OFFICIAL_PROFILE:
            # fbtenv.sh uses the architecture directory, not the convenience current link.
            compiler = state_dir / "toolchain" / f"{platform.machine()}-{platform.system().lower()}" / "bin/arm-none-eabi-gcc"
        toolchain = (state_dir / "toolchain").resolve()
        if not compiler.is_file() or toolchain not in compiler.resolve().parents:
            raise WorkbenchOperationError("COMPILER_NOT_READY", "Pinned local ARM compiler is missing or outside the configured toolchain")
        if not ufbt.is_file() or not os.access(ufbt, os.X_OK) or not os.access(compiler, os.X_OK):
            raise WorkbenchOperationError("COMPILER_NOT_READY", "uFBT and ARM compiler must be executable")
        fingerprint = hashlib.sha256()
        count = 0
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs.sort()
            for name in sorted(dirs + files):
                path = Path(directory) / name
                if path.is_symlink():
                    raise SandboxViolationError("Symlinks are not permitted inside SDK headers")
            for name in sorted(files):
                path = Path(directory) / name
                if not stat.S_ISREG(path.stat().st_mode):
                    raise SandboxViolationError("SDK header tree contains a non-regular file")
                fingerprint.update(path.relative_to(root).as_posix().encode() + b"\0" + _sha(path.read_bytes()).encode() + b"\n")
                count += 1
        identity = {
            **profile_spec(self.build_profile),
            "retrieval_corpus_commit": pin.momentum.git_commit, "sdk_artifact_sha256": state["sdk_sha256"],
            "hw_target": state["hw_target"], "sdk_state_sha256": _sha(state_path.read_bytes()),
            "sdk_opts_sha256": _sha(opts.read_bytes()), "sdk_header_tree_sha256": fingerprint.hexdigest(),
            "sdk_header_tree_file_count": count, "sdk_header_root": str(root),
            "ufbt_executable": str(ufbt.resolve()), "ufbt_executable_sha256": _sha(ufbt.read_bytes()),
            "arm_compiler": str(compiler.resolve()), "arm_compiler_sha256": _sha(compiler.read_bytes()),
        }
        if self.expected_sdk_identity is not None and identity != self.expected_sdk_identity:
            raise WorkbenchOperationError("SDK_IDENTITY_CHANGED", "SDK differs from the identity selected at run start")
        return identity

    def snapshot_source_hashes(self) -> dict[str, str]:
        """Hash the exact input set copied for compilation, including assets."""
        return self._copy_build_inputs(None)

    def published_artifact_status(self, artifacts: Any) -> list[dict[str, Any]]:
        """Revalidate deliverables using the layout written by _compile.

        Older publication records may omit size_bytes/absolute_path; path,
        rel_path and SHA-256 are required to identify the deliverable.
        """
        if not isinstance(artifacts, list):
            return [{'current_hash_matches': False}]
        root = self.sandbox.workspace_root
        records = root.parent / ('.' + root.name + '.flipperdev')
        publication_root = records / 'artifacts'
        statuses = []
        for artifact in artifacts:
            valid = False
            row = artifact if isinstance(artifact, dict) else {}
            try:
                path = Path(row['path'])
                relative = Path(row['rel_path'])
                expected_hash = row['sha256']
                published = path.relative_to(publication_root)
                safe = (
                    path.is_absolute() and '..' not in path.parts
                    and len(published.parts) >= 3
                    and re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}', published.parts[0])
                    and relative.parts == published.parts[1:]
                    and relative.parts[0] == 'dist' and relative.suffix == '.fap'
                    and isinstance(expected_hash, str) and re.fullmatch(r'[0-9a-f]{64}', expected_hash)
                    and ('absolute_path' not in row or row['absolute_path'] == str(path))
                )
                if safe:
                    cursor = records
                    for part in ('artifacts', *published.parts):
                        if cursor.is_symlink():
                            safe = False
                            break
                        cursor = cursor / part
                    safe = safe and not path.is_symlink() and stat.S_ISREG(path.stat().st_mode)
                if safe:
                    raw = path.read_bytes()
                    size = row.get('size_bytes')
                    valid = (_sha(raw) == expected_hash and
                             ('size_bytes' not in row or (type(size) is int and size == len(raw))))
            except (KeyError, TypeError, ValueError, OSError):
                valid = False
            statuses.append({**row, 'current_hash_matches': bool(valid)})
        return statuses

    def _copy_build_inputs(self, destination: Path | None) -> dict[str, str]:
        hashes: dict[str, str] = {}
        total = 0
        root = self.sandbox.workspace_root
        for directory, dirs, files in os.walk(root, followlinks=False):
            base = Path(directory)
            for name in dirs + files:
                if (base / name).is_symlink():
                    raise SandboxViolationError(f"Build input symlink prohibited: {(base / name).relative_to(root)}")
            if base == root:
                dirs[:] = [name for name in dirs if name not in {"dist", ".git"}]
                files = [name for name in files if name not in {"dist", ".git"}]
            dirs.sort()
            if destination is not None:
                (destination / base.relative_to(root)).mkdir(parents=True, exist_ok=True)
            for name in sorted(files):
                path = base / name
                rel = path.relative_to(root)
                if (name.casefold() in {"sconstruct", "sconscript"} or path.suffix.lower() in {".py", ".pyc", ".pyo"}
                        or name.startswith(".sconsign") or (path.suffix.lower() == ".fam" and rel.as_posix() != "application.fam")):
                    raise WorkbenchOperationError("UNSAFE_BUILD_INPUT", f"Executable build hooks or secondary manifests are prohibited: {rel}")
                if not stat.S_ISREG(path.stat().st_mode):
                    raise SandboxViolationError(f"Build input must be a regular file: {rel}")
                if path.stat().st_size > MAX_BUILD_INPUT_BYTES - total:
                    raise WorkbenchOperationError("BUILD_INPUT_TOO_LARGE", "Build inputs exceed 64 MiB")
                raw = path.read_bytes()
                total += len(raw)
                if total > MAX_BUILD_INPUT_BYTES:
                    raise WorkbenchOperationError("BUILD_INPUT_TOO_LARGE", "Build inputs exceed 64 MiB")
                if destination is not None:
                    (destination / rel).write_bytes(raw)
                hashes[rel.as_posix()] = _sha(raw)
        return hashes

    def _artifact_directory(self, call_id: str, *, create: bool = False) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,127}", call_id):
            raise WorkbenchOperationError("INVALID_CALL_ID", "Build call_id must be a safe bounded artifact identifier")
        root = self.sandbox.workspace_root
        directory = root.parent / ("." + root.name + ".flipperdev")
        for index, part in enumerate((None, "artifacts", call_id)):
            if part is not None:
                directory = directory / part
            if directory.is_symlink():
                raise SandboxViolationError("Artifact publication paths must not contain symlinks")
            if create:
                directory.mkdir(exist_ok=index < 2)
        if not create and directory.exists():
            raise WorkbenchOperationError("ARTIFACT_PATH_EXISTS", "Artifacts already exist for this call_id; choose a new call_id")
        return directory

    def _compile(self, args: CompileWithUfbtArgs, call_id: str, effects: dict[str, bool]) -> dict[str, Any]:
        identity = self.sdk_identity()
        self._artifact_directory(call_id)
        with tempfile.TemporaryDirectory(prefix="flipperdev-build-") as temporary:
            build_root = Path(temporary) / "application"
            build_root.mkdir()
            inputs = self._copy_build_inputs(build_root)
            manifest = self._validate_manifest((build_root / "application.fam").read_text(encoding="utf-8"))
            # Only the temporary copy reaches SCons. Validation occurred on the
            # exact copied manifest bytes, not an earlier mutable source version.
            effects["occurred"] = True
            log_options = {"log_path": self.build_log_path(call_id)} if hasattr(self, "build_log_path") else {}
            build_state = self.ufbt_state_dir
            if self.build_profile == OFFICIAL_PROFILE:
                build_state = prepare_official_build_state(Path(self.ufbt_state_dir), Path(temporary) / 'sdk')
            build = run_isolated_ufbt_build(build_root, state_dir=build_state, clean=args.clean, **log_options)
            try:
                after = self.sdk_identity()
                same_sdk = after == identity
                identity_error = None
            except (OSError, ValueError, SandboxViolationError) as exc:
                after, same_sdk, identity_error = None, False, str(exc)
            published = []
            if build.get("success") and same_sdk:
                candidates = []
                for artifact in build.get("fap_artifacts", []):
                    rel = Path(artifact["rel_path"])
                    if rel.is_absolute() or ".." in rel.parts or not rel.parts or rel.parts[0] != "dist" or rel.suffix != ".fap":
                        continue  # Existing .fap inputs elsewhere are never fresh outputs.
                    source = build_root / rel
                    if any(p.is_symlink() for p in [source, *source.parents] if p != build_root and build_root in p.parents):
                        raise SandboxViolationError("Build artifact symlinks are prohibited")
                    raw = source.read_bytes()
                    if _sha(raw) != artifact["sha256"]:
                        raise WorkbenchOperationError("ARTIFACT_HASH_MISMATCH", "Build artifact changed before publication")
                    if self.build_profile == OFFICIAL_PROFILE:
                        artifact = {**artifact, "target": require_artifact_profile(raw, self.build_profile)}
                    candidates.append((artifact, rel, raw))
                if candidates:
                    output_root = self._artifact_directory(call_id, create=True)
                    for artifact, rel, raw in candidates:
                        output = output_root / rel
                        output.parent.mkdir(parents=True, exist_ok=True)
                        with output.open("xb") as stream:
                            stream.write(raw)
                        published.append({**artifact, "path": str(output), "absolute_path": str(output)})
            build.update(
                success=bool(build.get("success") and same_sdk and published),
                fap_artifacts=published, sdk_identity=identity, sdk_identity_after=after,
                sdk_identity_unchanged=same_sdk, sdk_identity_error=identity_error,
                source_snapshot=inputs,
                source_snapshot_sha256=_sha(json.dumps(inputs, sort_keys=True).encode()),
                workspace_mode="temporary_copy_preserving_original",
                validated_manifest=manifest,
                isolation_limitations="Temporary inputs, sanitized environment and resource limits; network denial depends on existing runner/platform. Not a complete OS/filesystem sandbox.",
            )
            diagnostics = analyze_workspace_resources(build_root)
            self.last_build_result = build
            self.last_diagnostic_report = diagnostics.model_dump()
            return {"build": build, "resource_diagnostics_summary": {
                "passed_under_assumptions": diagnostics.passed_under_assumptions,
                "finding_count": len(diagnostics.findings), "findings": [f.model_dump() for f in diagnostics.findings],
            }}

    def _scaffold(self, args: ScaffoldApplicationArgs, mutations: list[FileMutationRecord]) -> dict[str, Any]:
        entry = args.app_id + "_app"
        files = {
            "application.fam": (
                "App(\n"
                f"    appid={json.dumps(args.app_id)},\n"
                f"    name={json.dumps(args.name, ensure_ascii=False)},\n"
                "    apptype=FlipperAppType.EXTERNAL,\n"
                f"    entry_point={json.dumps(entry)},\n"
                "    stack_size=4096,\n)\n"
            ),
            "main.c": (
                "#include <furi.h>\n\n"
                f"int32_t {entry}(void* context) {{\n"
                "    UNUSED(context);\n"
                "    return 0;\n}\n"
            ),
        }
        # Validate every destination before the first mutation; an existing second
        # target must not leave a newly written first file behind.
        for rel_path, content in files.items():
            target = self.sandbox.validate_path(rel_path)
            if target.exists():
                raise WorkbenchOperationError("SCAFFOLD_TARGET_EXISTS", f"Scaffold target already exists: {rel_path}")
            if len(content.encode("utf-8")) > self.sandbox.max_file_bytes:
                raise SandboxViolationError("Scaffold exceeds workspace file size limit")
        written = []
        for rel_path, content in files.items():
            out, mutation = self.sandbox.write_file(rel_path, content, overwrite=False)
            mutations.append(mutation)
            written.append(out)
        return {"app_id": args.app_id, "name": args.name, "template": args.template, "entry_point": entry, "files": written}

    def _patch(self, args: PatchFileArgs, mutations: list[FileMutationRecord]) -> dict[str, Any]:
        current = self.sandbox.read_file(args.rel_path)
        if current["sha256"] != args.expected_sha256:
            raise WorkbenchOperationError("STALE_FILE", "File changed since it was read; read it again before patching")
        # Sandbox read_file replaces malformed UTF-8 for display. Reject that case
        # rather than silently rewriting a binary/invalid byte sequence as text.
        if _sha(current["content"].encode("utf-8")) != current["sha256"]:
            raise WorkbenchOperationError("INVALID_UTF8", "Patching requires exact UTF-8 file contents")
        text = current["content"]
        first = text.find(args.old_text)
        if first < 0:
            raise WorkbenchOperationError("PATCH_TEXT_NOT_FOUND", "old_text does not occur in the file")
        if text.find(args.old_text, first + 1) >= 0:
            raise WorkbenchOperationError("PATCH_TEXT_NOT_UNIQUE", "old_text occurs more than once, including overlapping matches")
        if args.old_text == args.new_text:
            raise WorkbenchOperationError("EMPTY_PATCH", "old_text and new_text are identical")
        updated = text[:first] + args.new_text + text[first + len(args.old_text):]
        out, mutation = self.sandbox.write_file(args.rel_path, updated, overwrite=True)
        mutations.append(mutation)
        return {**out, "replacement_count": 1}

    def _read_sdk_header(self, args: ReadSdkHeaderArgs) -> tuple[dict[str, Any], str]:
        relative = Path(args.include_path)
        if (relative.is_absolute() or ".." in relative.parts or "\\" in args.include_path
                or "\x00" in args.include_path or relative.suffix.lower() not in {".h", ".hpp"}):
            raise SandboxViolationError("SDK header path must be relative, traversal-free, and end in .h or .hpp")
        state_dir, _, _, _ = self._sdk_metadata()
        profile = profile_spec(self.build_profile)
        sdk_root = state_dir / "current/sdk_headers/f7_sdk"
        if not sdk_root.is_dir():
            raise FileNotFoundError("Pinned SDK header root is not installed")
        sdk_sandbox = WorkspaceSandbox(sdk_root, max_file_bytes=MAX_SDK_HEADER_BYTES, allowed_extensions=frozenset({".h", ".hpp"}))
        target = sdk_sandbox.validate_path(args.include_path)
        if not target.is_file():
            raise FileNotFoundError(f"Header is not present at the exact SDK-relative path: {args.include_path}")
        if target.stat().st_size > MAX_SDK_HEADER_BYTES:
            raise SandboxViolationError("SDK header exceeds the bounded read limit")
        raw = target.read_bytes()
        text = raw.decode("utf-8")
        lines = text.splitlines(keepends=True)
        if args.start_line > max(1, len(lines)):
            raise WorkbenchOperationError("LINE_RANGE_OUT_OF_BOUNDS", f"Header has {len(lines)} lines")
        end = min(len(lines), args.start_line - 1 + args.max_lines)
        snippet = "".join(lines[args.start_line - 1:end])
        if len(snippet.encode("utf-8")) > MAX_SDK_SLICE_BYTES:
            raise WorkbenchOperationError("SDK_SLICE_TOO_LARGE", "Requested lines exceed 64 KiB; request fewer lines")
        return ({
            "include_path": args.include_path,
            "resolved_sdk_relative_path": target.relative_to(sdk_root).as_posix(),
            "path_resolution": "exact_sdk_relative_path_no_include_search",
            "sha256": _sha(raw), "slice_sha256": _sha(snippet.encode("utf-8")),
            "size_bytes": len(raw), "total_lines": len(lines),
            "start_line": args.start_line, "end_line": end,
            "has_more_lines": end < len(lines), "content": snippet,
            "git_commit": profile["firmware_commit"],
            "sdk_artifact_sha256": profile["sdk_artifact_sha256"],
            "build_profile": self.build_profile,
        }, f"{self.build_profile}@{profile['firmware_commit']}")

    def execute_tool_call(self, call: NormalizedToolCall) -> ToolExecutionReceipt:
        if call.tool_name not in _SCHEMAS:
            return super().execute_tool_call(call)
        started = time.perf_counter()
        mutations: list[FileMutationRecord] = []
        revisions: list[str] = []
        effects = {"occurred": False}
        validated: dict[str, Any] = {}
        permission = PermissionStatus.PERMITTED
        schema_valid = False
        success = False
        try:
            if call.parse_error:
                raise WorkbenchOperationError("INVALID_TOOL_CALL_JSON", call.parse_error)
            args = _SCHEMAS[call.tool_name].model_validate(call.arguments)
            validated = args.model_dump()
            schema_valid = True
            if isinstance(args, ScaffoldApplicationArgs):
                output = self._scaffold(args, mutations)
            elif isinstance(args, PatchFileArgs):
                output = self._patch(args, mutations)
            elif isinstance(args, CompileWithUfbtArgs):
                output = self._compile(args, call.call_id, effects)
            else:
                output, revision = self._read_sdk_header(args)
                revisions.append(revision)
            success = True
        except ValidationError as exc:
            permission = PermissionStatus.BLOCKED_INVALID_SCHEMA
            output = {"error": "SCHEMA_VALIDATION_ERROR", "validation_errors": exc.errors(include_url=False, include_context=False)}
        except SandboxViolationError as exc:
            permission = PermissionStatus.BLOCKED_SANDBOX_VIOLATION
            output = {"error": "SANDBOX_VIOLATION", "detail": str(exc)}
        except WorkbenchOperationError as exc:
            if not schema_valid:
                permission = PermissionStatus.BLOCKED_INVALID_SCHEMA
            output = {"error": exc.code, "detail": str(exc)}
        except FileNotFoundError as exc:
            output = {"error": "FILE_NOT_FOUND", "detail": str(exc)}
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            output = {"error": "LOCAL_FILE_ERROR", "detail": str(exc)}
        return ToolExecutionReceipt(
            call_id=call.call_id, tool_name=call.tool_name, schema_valid=schema_valid,
            permission_status=permission, validated_arguments=validated,
            side_effects_occurred=bool(mutations) or effects["occurred"], file_mutations=mutations,
            retrieved_revisions=revisions,
            execution_ms=round((time.perf_counter() - started) * 1000, 2),
            tool_result=NormalizedToolResult(
                call_id=call.call_id, tool_name=call.tool_name, success=success,
                output_json=output, is_error=not success,
            ),
        )
