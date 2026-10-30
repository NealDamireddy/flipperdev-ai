#!/usr/bin/env python3
"""Compile and execute Batch 059 app entrypoints with pinned NFC sources."""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
TRIAL = Path(__file__).resolve().parent
FW = ROOT / "Momentum-Firmware"
CANDIDATES_DEFAULT = ROOT / "data/luna_dataset_1800/batches/batch_059/validation_candidates.jsonl"
PROTOCOL_SOURCES = [
    FW / "lib/nfc/protocols/iso14443_3a/iso14443_3a.c",
    FW / "lib/nfc/protocols/iso15693_3/iso15693_3.c",
]
SUPPORT_SOURCES = [FW / "lib/toolbox/simple_array.c"]
MANIFEST_SOURCES = [
    FW / "lib/nfc/protocols/iso14443_3a/iso14443_3a.h",
    FW / "lib/nfc/protocols/iso14443_3a/iso14443_3a.c",
    FW / "lib/nfc/protocols/iso14443_3b/iso14443_3b.h",
    FW / "lib/nfc/protocols/iso14443_3b/iso14443_3b.c",
    FW / "lib/nfc/protocols/iso15693_3/iso15693_3.h",
    FW / "lib/nfc/protocols/iso15693_3/iso15693_3.c",
    FW / "lib/toolbox/simple_array.h",
    FW / "lib/toolbox/simple_array.c",
]
INCLUDES = [
    TRIAL / "include",
    ROOT / "data/luna_dataset_1800/host_oracle_trial/deps/mlib",
    FW,
    FW / "lib",
    FW / "furi",
    FW / "lib/nfc",
    FW / "lib/toolbox",
    FW / "lib/flipper_format",
    FW / "applications/services",
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", type=Path, default=CANDIDATES_DEFAULT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise SystemExit(f"refusing existing output directory: {output}")
    output.mkdir(parents=True)
    rows = [json.loads(line) for line in args.candidates.read_text().splitlines() if line.strip()]
    source_hashes = {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in MANIFEST_SOURCES}
    source_hashes.update({str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in [TRIAL / "include/furi.h", FW / "LICENSE", Path(__file__)]})
    results = []
    for row in rows:
        seed = row["seed"]
        cid = seed["candidate_id"]
        source = seed["exact_answer_files"]["main.c"]
        expected_oracle = {
            "b059_val_nfc_3a_uid_shape_01": "4-byte, 7-byte, and 10-byte UID setters succeed; a 5-byte setter fails and leaves the 7-byte UID and its length intact.",
            "b059_val_nfc_3a_cuid_sak_01": "For UID 04 51 62 73 84 95 A6, CUID is 0x738495A6; ATQA is copied unchanged; SAK 0x01 lacks bit 5 and 0x21 has bit 5.",
            "b059_val_nfc_15693_uid_canonical_01": "An 8-byte candidate 12 34 56 78 9A BC DE F0 is exposed as E0 34 56 78 9A BC DE F0, manufacturer id 0x34; a 7-byte proposal fails without changing the UID.",
        }[cid]
        app_file = output / f"{cid}.c"
        app_file.write_text(source)
        wrapper = output / f"{cid}_runner.c"
        entry = seed["exact_answer_files"]["application.fam"]
        marker = 'entry_point="'
        entry_name = entry.split(marker, 1)[1].split('"', 1)[0]
        wrapper.write_text(f"#include <stdint.h>\nint32_t {entry_name}(void*);\nint main(void) {{ return {entry_name}(0); }}\n")
        binary = output / cid
        command = ["clang", "-std=gnu11", "-O0", "-g", "-ffunction-sections", "-fdata-sections"]
        for inc in INCLUDES:
            command.extend(["-I", str(inc)])
        command.extend([str(app_file), str(wrapper), *(str(path) for path in PROTOCOL_SOURCES), *(str(path) for path in SUPPORT_SOURCES), "-Wl,-dead_strip", "-o", str(binary)])
        start = time.monotonic()
        compile_result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        compile_elapsed = round(time.monotonic() - start, 3)
        run_result = None
        run_elapsed = None
        if compile_result.returncode == 0:
            start = time.monotonic()
            run_result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=10)
            run_elapsed = round(time.monotonic() - start, 3)
        results.append({
            "candidate_id": cid,
            "app_sha256": sha(source.encode()),
            "oracle": expected_oracle,
            "compile_command": command,
            "compile_exit_code": compile_result.returncode,
            "compile_stdout": compile_result.stdout,
            "compile_stderr": compile_result.stderr,
            "compile_elapsed_seconds": compile_elapsed,
            "run_exit_code": run_result.returncode if run_result else None,
            "run_stdout": run_result.stdout if run_result else None,
            "run_stderr": run_result.stderr if run_result else None,
            "run_elapsed_seconds": run_elapsed,
        })
    report = {
        "batch": "059",
        "status": "passed" if all(x["compile_exit_code"] == 0 and x["run_exit_code"] == 0 for x in results) else "failed",
        "candidates_path": str(args.candidates.resolve()),
        "candidates_sha256": sha(args.candidates.read_bytes()),
        "host": subprocess.run(["uname", "-a"], capture_output=True, text=True).stdout.strip(),
        "compiler": subprocess.run(["clang", "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        "license": "GPL-3.0",
        "independent_oracle_basis": "Fixed arrays and literal expected values are derived directly from the reviewed pinned API contract and independently checked against the ISO UID-size/SAK rules; expected bytes are not computed by invoking the API under test.",
        "source_and_adapter_sha256": source_hashes,
        "dependency_note": "The candidate APIs are backed by actual pinned ISO14443-3A and ISO15693-3 implementations plus actual pinned SimpleArray. ISO14443-3B remains bound in the family seed and source-hash manifest but is not compiled because these three candidates do not call it. The host uses libc allocation and an assertion/check adapter in place of Furi runtime services. -dead_strip retains only referenced sections; no NFC protocol or SimpleArray behavior is substituted.",
        "results": results,
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "report": str(output / "report.json"), "candidate_results": [(r["candidate_id"], r["compile_exit_code"], r["run_exit_code"]) for r in results]}, indent=2))
    if report["status"] != "passed":
        raise SystemExit(1)

if __name__ == "__main__":
    main()
