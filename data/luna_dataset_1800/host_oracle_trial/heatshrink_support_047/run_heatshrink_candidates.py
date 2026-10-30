#!/usr/bin/env python3
"""Compile and run supplied Heatshrink app candidates against pinned source code.

The runner is a host oracle only. It does not use the SDK, a model, or a simulated codec.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import time
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATA = ROOT / "data/luna_dataset_1800"
FIRMWARE = ROOT / "Momentum-Firmware"
DEPS = DATA / "host_oracle_trial/deps"
HEATSHRINK_COMMIT = "7398ccc91652a33483245200cfa1a83b073bc206"
UZLIB_COMMIT = "6d60d651a4499a64f2e5b21b4cc08d98cb84b5c1"
FIRMWARE_COMMIT = "d3f89dfe2ef6b01839201598e9be1590cba80322"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def canonical_answer_hash(answer_files: dict[str, str]) -> str:
    digest = hashlib.sha256()
    for relative_path in sorted(answer_files):
        normalized_lines = [
            re.sub(r"\s+", " ", line.strip())
            for line in answer_files[relative_path].splitlines()
            if line.strip()
        ]
        digest.update(relative_path.encode())
        digest.update(b"\0")
        digest.update("\n".join(normalized_lines).encode())
        digest.update(b"\0")
    return digest.hexdigest()


def read_candidates(path: pathlib.Path, candidate_id: str | None = None) -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if candidate_id:
        rows = [row for row in rows if row.get("seed", {}).get("candidate_id") == candidate_id]
        if not rows:
            raise ValueError(f"candidate ID not found: {candidate_id}")
    for row in rows:
        seed = row.get("seed", {})
        if seed.get("task_family") != "scale_heatshrink_compression":
            raise ValueError(f"unsupported task family: {seed.get('task_family')!r}")
        if set(seed.get("source_paths", [])) != {"lib/toolbox/compress.h", "lib/toolbox/compress.c"}:
            raise ValueError(f"unexpected source paths for {seed.get('candidate_id')}")
        if seed.get("git_commit") != FIRMWARE_COMMIT:
            raise ValueError(f"unexpected firmware revision for {seed.get('candidate_id')}")
        for rel, expected in seed.get("sha256_hashes", {}).items():
            actual = sha256_file(FIRMWARE / rel)
            if actual != expected:
                raise ValueError(f"pinned source hash mismatch for {rel}: {actual} != {expected}")
    return rows


def verify_dependencies() -> dict[str, Any]:
    expected = {"heatshrink": HEATSHRINK_COMMIT, "uzlib": UZLIB_COMMIT}
    found: dict[str, Any] = {}
    for name, commit in expected.items():
        directory = DEPS / name
        actual = subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()
        if actual != commit:
            raise ValueError(f"{name} commit mismatch: {actual} != {commit}")
        license_file = directory / "LICENSE"
        found[name] = {
            "commit": actual,
            "license_path": str(license_file),
            "license_sha256": sha256_file(license_file),
            "license_text_sha256_bound": True,
        }
    mlib = DEPS / "mlib"
    found["mlib_host_header_support"] = {
        "commit": subprocess.check_output(["git", "-C", str(mlib), "rev-parse", "HEAD"], text=True).strip(),
        "license_path": str(mlib / "LICENSE"),
        "license_sha256": sha256_file(mlib / "LICENSE"),
        "headers_used_as_host_compile_support": ["m-core.h", "m-string.h"],
    }
    return found


def source_files() -> list[pathlib.Path]:
    return [
        FIRMWARE / "lib/toolbox/compress.c",
        DEPS / "heatshrink/heatshrink_encoder.c",
        DEPS / "heatshrink/heatshrink_decoder.c",
        DEPS / "uzlib/src/tinfgzip.c",
        DEPS / "uzlib/src/tinflate.c",
        DEPS / "uzlib/src/tinfzlib.c",
        DEPS / "uzlib/src/crc32.c",
        DEPS / "uzlib/src/adler32.c",
    ]


def make_compile_command(app_source: pathlib.Path, wrapper: pathlib.Path, binary: pathlib.Path) -> list[str]:
    includes = [
        HERE / "include",
        DATA / "host_oracle_trial/include",
        DEPS / "mlib",
        FIRMWARE,
        FIRMWARE / "lib",
        DEPS / "uzlib/src",
    ]
    command = ["clang", "-std=c11", "-O0", "-g", "-ffunction-sections", "-fdata-sections", "-fpack-struct=4"]
    for include in includes:
        command.extend(["-I", str(include)])
    command.extend(["-include", str(DATA / "host_oracle_trial/include/core/common_defines.h")])
    command.extend([str(wrapper), str(app_source)])
    command.extend(str(source) for source in source_files())
    command.extend(["-Wl,-dead_strip", "-o", str(binary)])
    return command


def run_one(row: dict[str, Any], out_dir: pathlib.Path, timeout: float) -> dict[str, Any]:
    seed = row["seed"]
    candidate_id = seed["candidate_id"]
    answer_files: dict[str, str] = seed["exact_answer_files"]
    fams = [name for name in answer_files if name.endswith(".fam")]
    c_files = [name for name in answer_files if name.endswith(".c")]
    if len(fams) != 1 or len(c_files) != 1:
        raise ValueError(f"{candidate_id}: expected one .fam and one .c answer file")
    fam_text = answer_files[fams[0]]
    match = re.search(r'entry_point\s*=\s*["\']([^"\']+)["\']', fam_text)
    if not match:
        raise ValueError(f"{candidate_id}: could not find entry_point in .fam")
    entry_point = match.group(1)
    if f"int32_t {entry_point}(void*" not in answer_files[c_files[0]]:
        raise ValueError(f"{candidate_id}: C source does not define .fam entry_point with int32_t(void*)")

    case_dir = out_dir / candidate_id
    case_dir.mkdir()
    app_source = case_dir / c_files[0]
    app_source.write_text(answer_files[c_files[0]])
    fam_path = case_dir / fams[0]
    fam_path.write_text(fam_text)
    wrapper = case_dir / "host_main.c"
    wrapper.write_text(f"#include <stdint.h>\nint32_t {entry_point}(void*);\nint main(void) {{ return {entry_point}(0); }}\n")
    binary = case_dir / "candidate_host_app"
    command = make_compile_command(app_source, wrapper, binary)
    (case_dir / "compile_command.json").write_text(json.dumps(command, indent=2) + "\n")

    start = time.monotonic()
    try:
        compiled = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        compile_seconds = time.monotonic() - start
    except subprocess.TimeoutExpired as exc:
        return {"candidate_id": candidate_id, "answer_files_sha256": {k: sha256_bytes(v.encode()) for k, v in answer_files.items()}, "canonical_answer_sha256": canonical_answer_hash(answer_files), "compile_timeout": True, "timeout_seconds": timeout, "stdout": exc.stdout, "stderr": exc.stderr}

    (case_dir / "compile.stdout.txt").write_text(compiled.stdout)
    (case_dir / "compile.stderr.txt").write_text(compiled.stderr)
    result: dict[str, Any] = {
        "candidate_id": candidate_id,
        "entry_point": entry_point,
        "answer_files_sha256": {k: sha256_bytes(v.encode()) for k, v in answer_files.items()},
        "canonical_answer_sha256": canonical_answer_hash(answer_files),
        "compile_command": command,
        "compile_exit_code": compiled.returncode,
        "compile_duration_seconds": round(compile_seconds, 4),
        "compile_stdout": compiled.stdout,
        "compile_stderr": compiled.stderr,
        "timeout_seconds": timeout,
    }
    if compiled.returncode == 0:
        start = time.monotonic()
        try:
            executed = subprocess.run([str(binary)], cwd=ROOT, capture_output=True, text=True, timeout=timeout)
            run_seconds = time.monotonic() - start
            result.update({
                "run_exit_code": executed.returncode,
                "run_duration_seconds": round(run_seconds, 4),
                "run_stdout": executed.stdout,
                "run_stderr": executed.stderr,
            })
            (case_dir / "run.stdout.txt").write_text(executed.stdout)
            (case_dir / "run.stderr.txt").write_text(executed.stderr)
        except subprocess.TimeoutExpired as exc:
            result.update({"run_timeout": True, "run_timeout_seconds": timeout, "run_stdout": exc.stdout, "run_stderr": exc.stderr})
    else:
        result["run_exit_code"] = None
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--candidate-id")
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    args = parser.parse_args()
    candidates_path = args.candidates.resolve()
    output = args.output.resolve()
    if output.exists():
        parser.error(f"output directory already exists: {output}")
    rows = read_candidates(candidates_path, args.candidate_id)
    deps = verify_dependencies()
    output.mkdir(parents=True)
    outcomes = [run_one(row, output, args.timeout_seconds) for row in rows]
    source_hashes = {str(path.relative_to(ROOT)): sha256_file(path) for path in source_files()}
    source_hashes.update({
        "Momentum-Firmware/lib/toolbox/compress.h": sha256_file(FIRMWARE / "lib/toolbox/compress.h"),
        "host_oracle_trial/deps/heatshrink/LICENSE": sha256_file(DEPS / "heatshrink/LICENSE"),
        "host_oracle_trial/deps/uzlib/LICENSE": sha256_file(DEPS / "uzlib/LICENSE"),
        "host_oracle_trial/deps/mlib/LICENSE": sha256_file(DEPS / "mlib/LICENSE"),
    })
    report = {
        "runner": str(pathlib.Path(__file__).resolve()),
        "runner_sha256": sha256_file(pathlib.Path(__file__).resolve()),
        "candidate_jsonl": str(candidates_path),
        "candidate_jsonl_sha256": sha256_file(candidates_path),
        "selected_candidate_ids": [row["seed"]["candidate_id"] for row in rows],
        "firmware_commit": FIRMWARE_COMMIT,
        "dependencies": deps,
        "source_hashes": source_hashes,
        "host_abi_adaptation": "-fpack-struct=4 is used to model the pinned firmware 32-bit structure alignment for compress.c's flexible-array layout assertion. It applies to the host candidate and every linked translation unit; this is not target-device evidence.",
        "codec_is_mocked": False,
        "sdk_used": False,
        "outcomes": outcomes,
    }
    report_path = output / "report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"report": str(report_path), "candidate_count": len(outcomes), "all_passed": all(x.get("compile_exit_code") == 0 and x.get("run_exit_code") == 0 for x in outcomes)}, indent=2))
    return 0 if all(x.get("compile_exit_code") == 0 and x.get("run_exit_code") == 0 for x in outcomes) else 1

if __name__ == "__main__":
    raise SystemExit(main())
