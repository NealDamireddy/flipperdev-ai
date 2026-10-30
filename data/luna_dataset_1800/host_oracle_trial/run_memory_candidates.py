#!/usr/bin/env python3
"""Run standalone memory-only candidate C apps against pinned host libraries.

This is a host oracle, not the firmware SDK build. It supports only explicitly
listed pure-memory families; mixed platform/API calls are reported unsupported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
from typing import Any


ROOT = pathlib.Path(__file__).resolve().parents[3]
TRIAL = pathlib.Path(__file__).resolve().parent
FW = ROOT / "Momentum-Firmware"
SUPPORTED = {
    "scale_flipper_format_memory_records",
    "scale_bit_lib_field_serialization",
    "scale_datetime_calendar_conversion",
    "v2_furi_string_builder",
    "scale_argument_parsing",
    "scale_string_integer",
    "scale_hex_conversion",
    "scale_varint_encoding",
    "scale_crc32_calculation",
    "scale_path_helpers",
    # SceneManager itself is a bounded state machine. This does not emulate or
    # provide GUI, ViewDispatcher, or hardware services.
    "gui_scene_manager_state_transitions",
    "toolbox_pretty_hex_dump",
    "toolbox_property_emission",
}
FORMAT_LIBS = [
    "lib/flipper_format/flipper_format.c",
    "lib/flipper_format/flipper_format_stream.c",
    "lib/toolbox/stream/stream.c",
    "lib/toolbox/stream/string_stream.c",
    "furi/core/string.c",
    "lib/toolbox/hex.c",
    "lib/toolbox/strint.c",
]
FAMILY_LIBS = {
    "scale_flipper_format_memory_records": FORMAT_LIBS,
    "scale_bit_lib_field_serialization": ["lib/bit_lib/bit_lib.c"],
    "scale_datetime_calendar_conversion": ["lib/datetime/datetime.c"],
    "v2_furi_string_builder": ["furi/core/string.c", "lib/toolbox/str_buffer.c"],
    "scale_argument_parsing": [
        "furi/core/string.c", "lib/toolbox/hex.c", "lib/toolbox/strint.c", "lib/toolbox/args.c",
    ],
    "scale_string_integer": ["lib/toolbox/strint.c"],
    "scale_hex_conversion": ["lib/toolbox/hex.c"],
    "scale_varint_encoding": ["lib/toolbox/varint.c"],
    "scale_crc32_calculation": ["lib/toolbox/crc32_calc.c"],
    "scale_path_helpers": ["furi/core/string.c", "lib/toolbox/path.c"],
    "gui_scene_manager_state_transitions": ["applications/services/gui/scene_manager.c"],
    "toolbox_pretty_hex_dump": ["furi/core/string.c", "lib/toolbox/pretty_format.c"],
    "toolbox_property_emission": ["furi/core/string.c", "lib/toolbox/property.c"],
}
SOURCE_DEPENDENCIES = {
    "lib/toolbox/args.c": [
        "furi/core/string.c", "lib/toolbox/hex.c", "lib/toolbox/strint.c",
    ],
    "lib/toolbox/path.c": ["furi/core/string.c"],
}
API_IMPLEMENTATIONS = {
    "furi_string_": ["furi/core/string.c"],
    "str_buffer_": ["lib/toolbox/str_buffer.c"],
    "args_": ["lib/toolbox/args.c"],
    "strint_": ["lib/toolbox/strint.c"],
    "hex_": ["lib/toolbox/hex.c"],
    "uint8_to_hex_chars": ["lib/toolbox/hex.c"],
    "varint_": ["lib/toolbox/varint.c"],
    "crc32_calc_buffer": ["lib/toolbox/crc32_calc.c"],
    "path_": ["lib/toolbox/path.c"],
    "pretty_format_": ["lib/toolbox/pretty_format.c"],
    "property_": ["lib/toolbox/property.c"],
}
PURE_SOURCE_PAIRS = {
    "furi/core/string.c", "furi/core/string.h",
    "lib/toolbox/str_buffer.c", "lib/toolbox/str_buffer.h",
    "lib/toolbox/args.c", "lib/toolbox/args.h",
    "lib/toolbox/strint.c", "lib/toolbox/strint.h",
    "lib/toolbox/hex.c", "lib/toolbox/hex.h",
    "lib/toolbox/varint.c", "lib/toolbox/varint.h",
    "lib/toolbox/crc32_calc.c", "lib/toolbox/crc32_calc.h",
    "lib/toolbox/path.c", "lib/toolbox/path.h",
    "lib/toolbox/pretty_format.c", "lib/toolbox/pretty_format.h",
    "lib/toolbox/property.c", "lib/toolbox/property.h",
    "lib/bit_lib/bit_lib.c", "lib/bit_lib/bit_lib.h",
    "lib/datetime/datetime.c", "lib/datetime/datetime.h",
    "applications/services/gui/scene_manager.c", "applications/services/gui/scene_manager.h",
    "lib/flipper_format/flipper_format.c", "lib/flipper_format/flipper_format.h",
    "lib/flipper_format/flipper_format_i.h", "lib/flipper_format/flipper_format_stream.c",
    "lib/flipper_format/flipper_format_stream.h", "lib/flipper_format/flipper_format_stream_i.h",
    "lib/toolbox/stream/stream.c", "lib/toolbox/stream/stream.h",
    "lib/toolbox/stream/string_stream.c", "lib/toolbox/stream/string_stream.h",
}

# scene_manager.c includes its private implementation header. m-array.h and
# m-core.h are pinned Mlib submodule headers used by SceneManagerIdStack; record
# these non-firmware implementation inputs alongside the per-row evidence.
RUNTIME_SUPPORT_HEADERS = {
    "gui_scene_manager_state_transitions": [
        "applications/services/gui/scene_manager_i.h",
    ],
}
RUNTIME_MLIB_HEADERS = {
    "gui_scene_manager_state_transitions": ["m-array.h", "m-core.h"],
}

# These are platform services, not behavior to emulate with a host shim. An
# app that calls one is excluded even if its primary family is otherwise pure.
UNSUPPORTED_CALLS = re.compile(
    r"\b(?:furi_hal_[A-Za-z0-9_]*|furi_(?:thread|mutex|message_queue|record|event_flag|semaphore)_[A-Za-z0-9_]*|"
    r"storage_[A-Za-z0-9_]*|filesystem_[A-Za-z0-9_]*|gui_[A-Za-z0-9_]*|view_[A-Za-z0-9_]*|"
    r"canvas_[A-Za-z0-9_]*|widget_[A-Za-z0-9_]*|submenu_[A-Za-z0-9_]*)\s*\("
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def runtime_support_evidence(family: str) -> dict[str, Any]:
    """Hash pinned private headers and submodule headers used by a family."""
    evidence: dict[str, Any] = {"firmware_headers": {}, "mlib": {}}
    for source_path in RUNTIME_SUPPORT_HEADERS.get(family, []):
        source = FW / source_path
        evidence["firmware_headers"][source_path] = {"sha256": sha256(source.read_bytes())}
    mlib_names = RUNTIME_MLIB_HEADERS.get(family, [])
    if mlib_names:
        mlib_root = TRIAL / "deps/mlib"
        commit = subprocess.run(
            ["git", "-C", str(mlib_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        evidence["mlib"] = {
            "commit": commit,
            "headers": {
                name: {"sha256": sha256((mlib_root / name).read_bytes())}
                for name in mlib_names
            },
        }
    return evidence


def canonical_hash(value: Any) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


def read_rows(path: pathlib.Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"Non-object JSONL row at {path}:{line_number}")
        rows.append(row)
    return rows


def parts(row: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    seed = row.get("seed") if isinstance(row.get("seed"), dict) else row
    if not isinstance(seed, dict):
        seed = {}
    return row, seed


def get_candidate_id(row: dict[str, Any]) -> str | None:
    top, seed = parts(row)
    value = seed.get("candidate_id", top.get("candidate_id"))
    return value if isinstance(value, str) and value else None


def get_family(row: dict[str, Any]) -> str | None:
    top, seed = parts(row)
    value = seed.get("task_family", top.get("task_family"))
    return value if isinstance(value, str) and value else None


def get_answers(row: dict[str, Any]) -> dict[str, str] | None:
    top, seed = parts(row)
    value = seed.get("exact_answer_files", top.get("exact_answer_files"))
    if not isinstance(value, dict) or not value or any(not isinstance(k, str) or not isinstance(v, str) for k, v in value.items()):
        return None
    for name in value:
        path = pathlib.PurePosixPath(name)
        if not name or "\\" in name or path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
            return None
    return value


def get_source_hashes(row: dict[str, Any]) -> dict[str, Any]:
    top, seed = parts(row)
    value = seed.get("sha256_hashes", top.get("sha256_hashes", {}))
    return value if isinstance(value, dict) else {}


def discover_entrypoint(fam: str) -> str | None:
    match = re.search(r'entry_point\s*=\s*"([A-Za-z_]\w*)"', fam)
    return match.group(1) if match else None


def compiler() -> str:
    return "clang"


def common_args() -> list[str]:
    return [
        compiler(), "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-D_DARWIN_C_SOURCE", "-O0", "-g", "-ffunction-sections", "-fdata-sections",
        "-Wno-unused-parameter",
        f"-I{TRIAL / 'include'}",
        f"-I{TRIAL / 'deps/mlib'}",
        f"-I{FW}", f"-I{FW / 'furi'}", f"-I{FW / 'lib'}",
        f"-I{FW / 'lib/flipper_format'}", f"-I{FW / 'lib/toolbox'}",
        f"-I{FW / 'applications/services'}",
        "-include", str(TRIAL / "include/core/common_defines.h"),
        "-include", "furi.h", "-include", "strings.h", "-include", "math.h",
    ]


def get_source_paths(row: dict[str, Any]) -> list[str]:
    top, seed = parts(row)
    value = seed.get("source_paths", top.get("source_paths", []))
    return value if isinstance(value, list) and all(isinstance(item, str) for item in value) else []


def select_library_sources(row: dict[str, Any], family: str, source_text: str) -> tuple[list[str], str | None]:
    bound_paths = get_source_paths(row)
    unknown = sorted(set(bound_paths) - PURE_SOURCE_PAIRS)
    if unknown:
        return [], f"candidate binds unsupported target sources: {unknown}"
    selected = list(FAMILY_LIBS[family])
    selected.extend(path for path in bound_paths if path.endswith(".c"))
    for symbol, implementations in API_IMPLEMENTATIONS.items():
        if re.search(rf"\b{re.escape(symbol)}[A-Za-z0-9_]*\s*\(", source_text):
            selected.extend(implementations)
    # Pull in real, source-level dependencies used by pinned implementations.
    pending = list(selected)
    while pending:
        source = pending.pop()
        for dependency in SOURCE_DEPENDENCIES.get(source, []):
            if dependency not in selected:
                selected.append(dependency)
                pending.append(dependency)
    return list(dict.fromkeys(selected)), None


def compile_library_sources(sources: list[str], library_dir: pathlib.Path) -> tuple[list[pathlib.Path], list[dict[str, Any]], str | None]:
    objects: list[pathlib.Path] = []
    metadata: list[dict[str, Any]] = []
    for source_path in sources:
        source = FW / source_path
        source_bytes = source.read_bytes()
        object_path = library_dir / (source_path.replace("/", "__") + ".o")
        command = [*common_args(), "-c", str(source), "-o", str(object_path)]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        except subprocess.TimeoutExpired:
            return [], metadata, f"Library compile timed out: {source_path}"
        metadata.append({
            "source_path": source_path,
            "source_sha256": sha256(source_bytes),
            "compile_returncode": result.returncode,
            "compile_stderr": result.stderr[:4000],
        })
        if result.returncode:
            return [], metadata, f"Library compile failed: {source_path}"
        objects.append(object_path)
    return objects, metadata, None


def run_row(row: dict[str, Any], input_path: pathlib.Path, output: pathlib.Path, index: int) -> dict[str, Any]:
    candidate_id = get_candidate_id(row)
    family = get_family(row)
    answers = get_answers(row)
    result: dict[str, Any] = {
        "candidate_id": candidate_id,
        "family": family,
        "input_file": str(input_path),
        "input_row_index": index,
        "status": "invalid_input",
    }
    if not candidate_id:
        result["reason"] = "missing candidate_id"
        return result
    if family not in SUPPORTED:
        result["status"] = "unsupported"
        result["reason"] = f"Host runtime oracle supports only {sorted(SUPPORTED)}"
        return result
    if answers is None:
        result["reason"] = "missing or invalid exact_answer_files"
        return result
    fam = answers.get("application.fam")
    entry = discover_entrypoint(fam) if isinstance(fam, str) else None
    if not entry:
        result["reason"] = "application.fam missing or entry_point is not parseable"
        return result
    c_files = {name: content for name, content in answers.items() if name.endswith(".c")}
    if not c_files:
        result["reason"] = "no C source file in exact_answer_files"
        return result
    source_text = "\n".join(c_files.values())
    unsupported_match = UNSUPPORTED_CALLS.search(source_text)
    if unsupported_match:
        result["status"] = "unsupported"
        result["reason"] = f"candidate calls platform API {unsupported_match.group(0).strip()}"
        return result

    row_dir = output / f"{index:03d}_{re.sub(r'[^A-Za-z0-9_.-]', '_', candidate_id)}"
    row_dir.mkdir()
    for name, content in answers.items():
        dest = row_dir / pathlib.PurePosixPath(name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    wrapper = row_dir / "host_main.c"
    wrapper.write_text(
        "#include <stddef.h>\n#include <stdint.h>\n"
        f"extern int32_t {entry}(void*);\nint main(void) {{ return {entry}(NULL); }}\n",
        encoding="utf-8",
    )
    sources = [row_dir / pathlib.PurePosixPath(name) for name in sorted(c_files)]
    exe = row_dir / "candidate"
    lib_dir = output / "compiled_libraries" / family
    lib_dir.mkdir(parents=True, exist_ok=True)
    library_sources, source_error = select_library_sources(row, family, source_text)
    if source_error:
        result["status"] = "unsupported"
        result["reason"] = source_error
        return result
    objects, library_metadata, library_error = compile_library_sources(library_sources, lib_dir)
    result.update({
        "entry_point": entry,
        "answer_files_sha256": canonical_hash(answers),
        "answer_c_sha256": {name: sha256(content.encode()) for name, content in sorted(c_files.items())},
        "bound_source_sha256": get_source_hashes(row),
        "runtime_library_sources": library_metadata,
        "runtime_support_headers": runtime_support_evidence(family),
    })
    if library_error:
        result["status"] = "compile_failed"
        result["reason"] = library_error
        return result
    command = [
        *common_args(), *(str(source) for source in sources), str(wrapper),
        *(str(obj) for obj in objects), "-Wl,-dead_strip", "-lm", "-o", str(exe),
    ]
    result["compile_command"] = command
    try:
        compile_result = subprocess.run(command, capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        result["status"] = "compile_timeout"
        return result
    result["compile_returncode"] = compile_result.returncode
    result["compile_stdout"] = compile_result.stdout[:3000]
    result["compile_stderr"] = compile_result.stderr[:5000]
    if compile_result.returncode:
        result["status"] = "compile_failed"
        return result
    try:
        run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
    except subprocess.TimeoutExpired as exc:
        result["status"] = "timeout"
        for key, value in (("stdout", exc.stdout), ("stderr", exc.stderr)):
            result[key] = value.decode(errors="replace") if isinstance(value, bytes) else (value or "")
        return result
    result.update({
        "status": "passed" if run.returncode == 0 else "runtime_failed",
        "exit_code": run.returncode,
        "stdout": run.stdout[:4000],
        "stderr": run.stderr[:5000],
    })
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=pathlib.Path, required=True, help="JSONL with candidate rows or nested seed rows")
    parser.add_argument("--output", type=pathlib.Path, required=True, help="new, nonexistent output directory")
    parser.add_argument("--candidate-id", action="append", dest="candidate_ids", help="run only this candidate ID; repeat to select several")
    args = parser.parse_args()
    input_path = args.candidates.expanduser().resolve(strict=True)
    output = args.output.expanduser().absolute()
    if output.exists():
        parser.error(f"output must be a new directory; refusing to overwrite: {output}")
    try:
        rows = read_rows(input_path)
    except (OSError, UnicodeError, ValueError) as exc:
        parser.error(str(exc))
    requested = set(args.candidate_ids or [])
    if requested:
        found = {get_candidate_id(row) for row in rows}
        missing = requested - found
        if missing:
            parser.error(f"candidate IDs not found: {sorted(missing)}")
        rows = [row for row in rows if get_candidate_id(row) in requested]
    if not rows:
        parser.error("no candidate rows selected")
    output.mkdir(parents=True, exist_ok=False)
    results = [run_row(row, input_path, output, index) for index, row in enumerate(rows, 1)]
    report = {
        "schema_version": 1,
        "purpose": "standalone host execution gate for explicitly supported pure-library and state-machine examples; results do not constitute semantic acceptance",
        "host": "macOS arm64",
        "compiler": subprocess.run([compiler(), "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        "input_path": str(input_path),
        "input_sha256": sha256(input_path.read_bytes()),
        "per_candidate_run_timeout_seconds": 5,
        "supported_families": sorted(SUPPORTED),
        "results": results,
        "status_counts": {
            status: sum(item["status"] == status for item in results)
            for status in ("passed", "runtime_failed", "timeout", "compile_failed", "compile_timeout", "unsupported", "invalid_input")
        },
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for item in results:
        print(item.get("candidate_id"), item["status"], item.get("exit_code", ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
