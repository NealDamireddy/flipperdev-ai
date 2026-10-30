"""Write exporter inputs only after independent static and cross-batch review."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
RUN = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from flipperdev.data_pipeline.pilot_dry_run import PilotCandidateRecord


rows = [json.loads(line) for line in (ROOT / "data/synthetic_batch_v2/candidates.jsonl").read_text().splitlines() if line.strip()]
gates = {r["candidate_id"]: r for r in json.loads((RUN / "standard_gate_records.json").read_text())}
builds = {r["candidate_id"]: r for r in json.loads((RUN / "fresh_builds.json").read_text())["positive_builds"]}
cross = json.loads((RUN / "cross_batch_checks.json").read_text())
accepted, rejected, instructions, reviews = [], [], [], []

for row in rows:
    seed = row["seed"]
    cid = seed["candidate_id"]
    source = PilotCandidateRecord.model_validate(gates[cid])
    build = builds[cid]
    static_issues = []
    if cid == "v2_event_flag_lifecycle":
        static_issues.append(
            "STATIC_BEHAVIOR_FAILURE: Momentum-Firmware/furi/core/event_flag.c returns event flags before clearing; after bits 0 and 1 are set, furi_event_flag_clear(flags, bit0) returns pre-clear 0x3, but the candidate requires 0x2 and furi_check aborts before the following getter verifies remaining state."
        )
    if not build["compile_success"]:
        static_issues.append("FRESH_PINNED_BUILD_FAILED: retained independent compile failed")
    if not cross["all_checks_pass"]:
        static_issues.append("CROSS_BATCH_OR_HELDOUT_CHECK_FAILED: strict cross-batch audit did not pass")
    if not source.accepted:
        static_issues.extend(source.rejection_reasons)

    final_reasons = list(dict.fromkeys(static_issues))
    is_accepted = not final_reasons
    # Keep the standard gate report separately; expose the independent fresh FAP evidence on the final record.
    verification = source.verification.model_copy(update={
        "fap_artifacts": build["fap_artifacts"],
        "ufbt_build_ran": True,
        "ufbt_build_succeeded": build["compile_success"],
        "compiler_error_count": sum(1 for d in build["diagnostics"] if d["severity"] in ("error", "fatal error")),
    })
    record = source.model_copy(update={
        "verification": verification,
        "accepted": is_accepted,
        "rejection_reasons": final_reasons,
    })
    target = accepted if is_accepted else rejected
    target.append(record.model_dump(mode="json"))
    reviews.append({
        "candidate_id": cid,
        "split": row["split"],
        "accepted": is_accepted,
        "rejection_reasons": final_reasons,
        "fresh_build_success": build["compile_success"],
        "fresh_fap_artifacts": build["fap_artifacts"],
        "source_hashes_before_build": build["source_sha256_before_build"],
        "static_behavior_and_lifecycle_review": (
            "PASS: expected exact string/length, reset-to-empty, and free; no leaked allocation on successful path."
            if cid == "v2_string_builder" else
            "PASS: nonblocking acquire/release result codes and count transitions match pinned semaphore semantics; free on successful path."
            if cid == "v2_semaphore_capacity" else
            "FAIL: clear return value is pre-clear bitset; assertion expects post-clear state and prevents reaching the subsequent getter check. Allocation is freed on intended success path, but behavior cannot complete."
        ),
    })
    if is_accepted:
        instructions.append({
            "synthetic_id": f"{cid}_syn01",
            "parent_candidate_id": cid,
            "split": row["split"],
            "instruction": seed["developer_prompt"],
            "rationale": seed["architectural_explanation"],
            "generator": row["generator"],
        })

for name, values in (("accepted.jsonl", accepted), ("rejected.jsonl", rejected), ("instructions.jsonl", instructions)):
    path = ROOT / "data/synthetic_batch_v2" / name
    if path.exists():
        raise SystemExit(f"refusing to overwrite existing {path}")
    path.write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n" for x in values), encoding="utf-8")

(RUN / "candidate_reviews.json").write_text(json.dumps(reviews, indent=2, sort_keys=True) + "\n", encoding="utf-8")
