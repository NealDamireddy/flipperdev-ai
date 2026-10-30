"""Independently verify only the changed event-flag candidate in revision 2."""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
REV = ROOT / "data/synthetic_batch_v2/revision2"
RUN = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from flipperdev.config import load_firmware_pin
from flipperdev.data_pipeline.pilot_dry_run import (
    RawCandidateSeed,
    PilotCandidateRecord,
    _compute_deduplication_hash,
    load_corpus_manifest_index,
    verify_and_build_candidate_record,
)
from flipperdev.evaluation.held_out_benchmark import HELD_OUT_TASK_FAMILIES, SdkSymbolOracle
from flipperdev.verification.ufbt_env import compile_app


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


initial_path = ROOT / "data/synthetic_batch_v2/candidates.jsonl"
revision_path = ROOT / "data/synthetic_batch_v2/candidates_revision2.jsonl"
assignment_path = ROOT / "data/synthetic_batch_v2/assignment.json"
initial_rows = [json.loads(x) for x in initial_path.read_text().splitlines() if x.strip()]
revision_bytes = revision_path.read_bytes()
rows = [json.loads(x) for x in revision_bytes.decode().splitlines() if x.strip()]
initial = {r["seed"]["candidate_id"]: r for r in initial_rows}
current = {r["seed"]["candidate_id"]: r for r in rows}
initial_lines = {json.loads(line)["seed"]["candidate_id"]: line for line in initial_path.read_text().splitlines() if line.strip()}
revision_lines = {json.loads(line)["seed"]["candidate_id"]: line for line in revision_path.read_text().splitlines() if line.strip()}
if set(initial) != set(current) or len(rows) != 3:
    raise SystemExit("revision 2 changed candidate set or row count")
changed_ids = [cid for cid in current if current[cid] != initial[cid]]
if changed_ids != ["v2_event_flag_lifecycle"]:
    raise SystemExit(f"expected only event flag candidate to change, got {changed_ids}")
for cid in set(current) - set(changed_ids):
    if current[cid] != initial[cid] or revision_lines[cid] != initial_lines[cid]:
        raise SystemExit(f"unchanged row {cid} differs")

assignment = json.loads(assignment_path.read_text())
assigned = {x["candidate_id"]: x for x in assignment["families"]}
changed = current["v2_event_flag_lifecycle"]
seed = RawCandidateSeed.model_validate(changed["seed"])
target = assigned[seed.candidate_id]
if (seed.task_family != target["family"] or changed["split"] != target["split"]
        or seed.source_paths != target["sources"]):
    raise SystemExit("revision changes assignment family, split, or pinned source paths")

started = utc()
old_accepted = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/accepted.jsonl").read_text().splitlines() if x.strip()]
old_rejected = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/rejected.jsonl").read_text().splitlines() if x.strip()]
old_instructions = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/instructions.jsonl").read_text().splitlines() if x.strip()]
if len(old_accepted) != 2 or len(old_rejected) != 1 or len(old_instructions) != 2:
    raise SystemExit("baseline evidence counts differ from reviewed first run")
prior_records = {r["candidate_id"]: r for r in old_accepted}
for cid in ("v2_string_builder", "v2_semaphore_capacity"):
    if current[cid] != initial[cid] or cid not in prior_records:
        raise SystemExit(f"cannot reuse prior evidence for {cid}")
    prior_seed = initial[cid]["seed"]
    prior_record = prior_records[cid]
    if (prior_record["exact_answer_files"] != prior_seed["exact_answer_files"]
            or prior_record["task_family"] != prior_seed["task_family"]
            or prior_record["source_paths"] != prior_seed["source_paths"]):
        raise SystemExit(f"prior accepted record does not match unchanged source {cid}")

pin = load_firmware_pin()
manifest = load_corpus_manifest_index()
# Cross-batch deduplication includes previously accepted batch-v2 and v1 answers.
v1_accepted = [json.loads(x) for x in (ROOT / "data/pilot_dry_run/accepted.jsonl").read_text().splitlines() if x.strip()]
seen = {r["deduplication_hash"] for r in old_accepted + v1_accepted}
record = verify_and_build_candidate_record(seed, manifest, SdkSymbolOracle(), seen)

# Strict held-out scan over all text and paths in the corrected seed.
all_text = "\n".join([
    seed.task_family, *seed.source_paths, *seed.exact_answer_files.keys(),
    seed.developer_prompt, seed.architectural_explanation, *seed.exact_answer_files.values(),
])
import re
identifiers = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", all_text))
reserved_families = set(HELD_OUT_TASK_FAMILIES)
reserved_paths = {p for item in HELD_OUT_TASK_FAMILIES.values() for p in item["reserved_paths"]}
reserved_symbols = {s for item in HELD_OUT_TASK_FAMILIES.values() for s in item["reserved_symbols"]}
heldout_hits = {
    "family_ids": sorted(reserved_families & identifiers),
    "paths": sorted(p for p in reserved_paths if p in all_text),
    "symbols": sorted(reserved_symbols & identifiers),
}

# Explicit same-split/cross-split collision audit against v1 and unchanged v2 rows.
def normalized(s: str) -> str:
    return " ".join(s.casefold().split())

def answer_hash(files: dict[str, str]) -> str:
    comments = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
    body = "\x00".join(sorted(re.sub(r"\s+", "", comments.sub("", s)) for s in files.values()))
    return sha(body.encode())

collisions = []
for other_id, other in {**{k: v for k, v in current.items() if k != seed.candidate_id},
                        **{r["candidate_id"]: {"seed": r} for r in v1_accepted}}.items():
    other_seed = other["seed"]
    hits = {
        "same_family": seed.task_family == other_seed["task_family"],
        "same_source_paths": bool(set(seed.source_paths) & set(other_seed["source_paths"])),
        "same_normalized_answer": answer_hash(seed.exact_answer_files) == answer_hash(other_seed["exact_answer_files"]),
        "same_instruction": normalized(seed.developer_prompt) == normalized(other_seed["developer_prompt"]),
    }
    if any(hits.values()):
        collisions.append({"candidate_id": other_id, **hits})

if any(heldout_hits.values()) or collisions:
    raise SystemExit(f"strict cross-batch contamination/duplicate scan failed: {heldout_hits}; {collisions}")

app = RUN / "workspaces/v2_event_flag_lifecycle/positive"
app.mkdir(parents=True, exist_ok=False)
source_hashes = {}
for rel, content in seed.exact_answer_files.items():
    path = app / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    source_hashes[rel] = sha(path.read_bytes())
build_started = utc()
build = compile_app(app)
build_finished = utc()
(RUN / "logs/event_flag_revision2.stdout.log").write_text(build.stdout, encoding="utf-8")
(RUN / "logs/event_flag_revision2.stderr.log").write_text(build.stderr, encoding="utf-8")
faps = []
for rel in build.fap_paths:
    data = (app / rel).read_bytes()
    faps.append({"rel_path": rel, "size_bytes": len(data), "sha256": sha(data)})
sdk_path = ROOT / ".ufbt/download" / Path(pin.momentum.sdk.url).name
build_evidence = {
    "candidate_id": seed.candidate_id,
    "run_started_utc": build_started,
    "run_finished_utc": build_finished,
    "app_workspace": str(app),
    "fresh_workspace": True,
    "sdk_commit": pin.momentum.git_commit,
    "sdk_api_version": pin.momentum.api_version,
    "pin_version": pin.pin_version,
    "sdk_zip_expected_sha256": pin.momentum.sdk.sha256,
    "sdk_zip_actual_sha256": sha(sdk_path.read_bytes()),
    "source_sha256_before_build": source_hashes,
    "compile_success": build.success,
    "returncode": build.returncode,
    "diagnostics": [d.__dict__ for d in build.diagnostics],
    "fap_artifacts": faps,
    "stdout_log": str(RUN / "logs/event_flag_revision2.stdout.log"),
    "stderr_log": str(RUN / "logs/event_flag_revision2.stderr.log"),
}
write_json(RUN / "event_flag_fresh_build.json", build_evidence)
write_json(RUN / "event_flag_standard_gate.json", record.model_dump(mode="json"))

if build.success:
    verification = record.verification.model_copy(update={
        "fap_artifacts": faps,
        "ufbt_build_ran": True,
        "ufbt_build_succeeded": True,
        "compiler_error_count": sum(d.severity in ("error", "fatal error") for d in build.diagnostics),
    })
    record = record.model_copy(update={"verification": verification, "accepted": True, "rejection_reasons": []})
else:
    record = record.model_copy(update={
        "verification": record.verification.model_copy(update={"fap_artifacts": faps, "ufbt_build_ran": True, "ufbt_build_succeeded": False}),
        "accepted": False,
        "rejection_reasons": list(record.rejection_reasons) + ["FRESH_PINNED_BUILD_FAILED"],
    })

write_json(RUN / "revision_comparison.json", {
    "run_started_utc": started,
    "revision2_input": str(revision_path),
    "revision2_input_sha256": sha(revision_bytes),
    "initial_input": str(initial_path),
    "initial_input_sha256": sha(initial_path.read_bytes()),
    "candidate_ids": sorted(current),
    "changed_candidate_ids": changed_ids,
    "unchanged_candidates_byte_equivalent_objects": ["v2_string_builder", "v2_semaphore_capacity"],
    "reused_prior_accepted_ids": ["v2_string_builder", "v2_semaphore_capacity"],
    "initial_accepted_count": len(old_accepted),
    "initial_rejected_count": len(old_rejected),
    "changed_source_hashes": source_hashes,
    "corrected_candidate_accepted": record.accepted,
    "corrected_candidate_rejection_reasons": record.rejection_reasons,
    "strict_heldout_hits": heldout_hits,
    "strict_cross_batch_duplicates_or_overlaps": collisions,
    "fresh_build_success": build.success,
    "run_finished_utc": utc(),
})
write_json(RUN / "revised_event_record.json", record.model_dump(mode="json"))
