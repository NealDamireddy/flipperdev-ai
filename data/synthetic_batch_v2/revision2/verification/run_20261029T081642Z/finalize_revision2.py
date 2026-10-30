"""Assemble revision-two inputs, reusing verified records only for unchanged rows."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
REV = ROOT / "data/synthetic_batch_v2/revision2"
RUN = Path(__file__).resolve().parent

accepted = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/accepted.jsonl").read_text().splitlines() if x.strip()]
initial_rejected = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/rejected.jsonl").read_text().splitlines() if x.strip()]
changed_record = json.loads((RUN / "revised_event_record.json").read_text())
if not changed_record["accepted"]:
    raise SystemExit("corrected event flag row is not accepted")
accepted.append(changed_record)
accepted.sort(key=lambda x: x["candidate_id"])

rejected: list[dict] = []
instructions = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/instructions.jsonl").read_text().splitlines() if x.strip()]
revision_rows = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/candidates_revision2.jsonl").read_text().splitlines() if x.strip()]
event = next(r for r in revision_rows if r["seed"]["candidate_id"] == "v2_event_flag_lifecycle")
seed = event["seed"]
instructions.append({
    "synthetic_id": "v2_event_flag_lifecycle_syn01",
    "parent_candidate_id": seed["candidate_id"],
    "split": event["split"],
    "instruction": seed["developer_prompt"],
    "rationale": seed["architectural_explanation"],
    "generator": event["generator"],
})
instructions.sort(key=lambda x: x["synthetic_id"])

for filename, rows in (("accepted.jsonl", accepted), ("rejected.jsonl", rejected), ("instructions.jsonl", instructions)):
    path = REV / filename
    if path.exists():
        raise SystemExit(f"refusing to overwrite existing {path}")
    path.write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n" for x in rows), encoding="utf-8")

report = {
    "lineage": {
        "first_run_accepted_count": 2,
        "first_run_rejected_count": len(initial_rejected),
        "superseded_initial_rejection": [
            {"candidate_id": x["candidate_id"], "rejection_reasons": x["rejection_reasons"]}
            for x in initial_rejected
        ],
        "revision2_changed_candidate": "v2_event_flag_lifecycle",
        "unchanged_evidence_reused": ["v2_string_builder", "v2_semaphore_capacity"],
        "changed_candidate_standard_and_fresh_review": str(RUN / "event_flag_fresh_build.json"),
    },
    "final_counts": {"accepted": len(accepted), "rejected": len(rejected), "instructions": len(instructions)},
    "rejected_ids": [x["candidate_id"] for x in rejected],
    "accepted_ids": [x["candidate_id"] for x in accepted],
    "instruction_splits": {x["parent_candidate_id"]: x["split"] for x in instructions},
}
(RUN / "final_assembly.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
