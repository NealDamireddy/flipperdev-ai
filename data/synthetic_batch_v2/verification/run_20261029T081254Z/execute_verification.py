"""Independent, retained verification run for synthetic_batch_v2."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUN = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from flipperdev.config import load_firmware_pin
from flipperdev.data_pipeline.pilot_dry_run import (
    RawCandidateSeed,
    load_corpus_manifest_index,
    verify_and_build_candidate_record,
)
from flipperdev.evaluation.held_out_benchmark import SdkSymbolOracle
from flipperdev.verification.ufbt_env import compile_app


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, obj: object) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


input_path = ROOT / "data/synthetic_batch_v2/candidates.jsonl"
assignment_path = ROOT / "data/synthetic_batch_v2/assignment.json"
raw = input_path.read_bytes()
assignment = json.loads(assignment_path.read_text(encoding="utf-8"))
rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
if len(rows) != 3:
    raise SystemExit(f"expected 3 candidate rows, found {len(rows)}")

pin = load_firmware_pin()
manifest = load_corpus_manifest_index()
oracle = SdkSymbolOracle()
seen: set[str] = set()
records = []
builds = []
run_started = stamp()
write_json(RUN / "input_snapshot.json", {
    "run_started_utc": run_started,
    "input_path": str(input_path),
    "input_sha256": sha(raw),
    "assignment_path": str(assignment_path),
    "assignment_sha256": sha(assignment_path.read_bytes()),
    "candidate_count": len(rows),
    "firmware_commit": pin.momentum.git_commit,
    "pin_version": pin.pin_version,
    "api_version": pin.momentum.api_version,
    "sdk_zip_sha256_expected": pin.momentum.sdk.sha256 if pin.momentum.sdk else None,
})

for row in rows:
    seed = RawCandidateSeed.model_validate(row["seed"])
    record = verify_and_build_candidate_record(seed, manifest, oracle, seen)
    records.append(record)
    candidate_id = seed.candidate_id
    app = RUN / "workspaces" / candidate_id / "positive"
    app.mkdir(parents=True, exist_ok=False)
    source_hashes = {}
    for rel, content in seed.exact_answer_files.items():
        target = app / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        source_hashes[rel] = sha(target.read_bytes())

    build_started = stamp()
    result = compile_app(app)
    build_finished = stamp()
    (RUN / "logs" / f"{candidate_id}.stdout.log").write_text(result.stdout, encoding="utf-8")
    (RUN / "logs" / f"{candidate_id}.stderr.log").write_text(result.stderr, encoding="utf-8")
    faps = []
    for rel in result.fap_paths:
        data = (app / rel).read_bytes()
        faps.append({"rel_path": rel, "size_bytes": len(data), "sha256": sha(data)})
    build_entry = {
        "candidate_id": candidate_id,
        "run_started_utc": build_started,
        "run_finished_utc": build_finished,
        "app_workspace": str(app),
        "sdk_state_dir": str(ROOT / ".ufbt"),
        "sdk_zip_path": str(ROOT / ".ufbt/download" / Path(pin.momentum.sdk.url).name),
        "sdk_zip_sha256_actual": sha((ROOT / ".ufbt/download" / Path(pin.momentum.sdk.url).name).read_bytes()),
        "source_sha256_before_build": source_hashes,
        "compile_success": result.success,
        "returncode": result.returncode,
        "diagnostics": [d.__dict__ for d in result.diagnostics],
        "fap_artifacts": faps,
        "stdout_log": str(RUN / "logs" / f"{candidate_id}.stdout.log"),
        "stderr_log": str(RUN / "logs" / f"{candidate_id}.stderr.log"),
    }
    builds.append(build_entry)
    write_json(RUN / "logs" / f"{candidate_id}.build.json", build_entry)
    write_json(RUN / "logs" / f"{candidate_id}.standard_gate.json", record.model_dump(mode="json"))

# One deliberately broken negative control in its own fresh app directory.
control_id = "negative_control_syntax_error"
control = RUN / "workspaces" / control_id
control.mkdir(parents=True, exist_ok=False)
control_fam = rows[0]["seed"]["exact_answer_files"]["application.fam"]
(control / "application.fam").write_text(control_fam, encoding="utf-8")
(control / "main.c").write_text("#include <furi.h>\n\nint32_t syntax_control(void* p) {\n    this is a deliberate syntax error;\n    return 0;\n}\n", encoding="utf-8")
control_started = stamp()
control_result = compile_app(control)
control_finished = stamp()
(RUN / "logs" / f"{control_id}.stdout.log").write_text(control_result.stdout, encoding="utf-8")
(RUN / "logs" / f"{control_id}.stderr.log").write_text(control_result.stderr, encoding="utf-8")
control_entry = {
    "candidate_id": control_id,
    "run_started_utc": control_started,
    "run_finished_utc": control_finished,
    "app_workspace": str(control),
    "source_sha256_before_build": {
        "application.fam": sha((control / "application.fam").read_bytes()),
        "main.c": sha((control / "main.c").read_bytes()),
    },
    "expected_compile_success": False,
    "compile_success": control_result.success,
    "returncode": control_result.returncode,
    "diagnostics": [d.__dict__ for d in control_result.diagnostics],
    "fap_paths": control_result.fap_paths,
    "stdout_log": str(RUN / "logs" / f"{control_id}.stdout.log"),
    "stderr_log": str(RUN / "logs" / f"{control_id}.stderr.log"),
    "control_passed": (not control_result.success and not control_result.fap_paths),
}
write_json(RUN / "logs" / f"{control_id}.build.json", control_entry)

write_json(RUN / "standard_gate_records.json", [r.model_dump(mode="json") for r in records])
write_json(RUN / "fresh_builds.json", {"positive_builds": builds, "negative_control": control_entry})
write_json(RUN / "run_status.json", {
    "run_started_utc": run_started,
    "run_finished_utc": stamp(),
    "status": "EVIDENCE_CAPTURED_REQUIRES_STATIC_REVIEW",
    "candidate_count": len(records),
    "positive_builds_succeeded": sum(bool(b["compile_success"]) for b in builds),
    "negative_control_passed": control_entry["control_passed"],
})
