"""Strict split, held-out contamination, and duplication audit."""
from __future__ import annotations

import difflib
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
RUN = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from flipperdev.evaluation.held_out_benchmark import HELD_OUT_TASK_FAMILIES


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def answer_digest(files: dict[str, str]) -> str:
    c_comments = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
    chunks = [re.sub(r"\s+", "", c_comments.sub("", content)) for content in files.values()]
    return hashlib.sha256("\x00".join(sorted(chunks)).encode()).hexdigest()


rows = [json.loads(x) for x in (ROOT / "data/synthetic_batch_v2/candidates.jsonl").read_text().splitlines() if x.strip()]
v1_parent_rows = [json.loads(x) for x in (ROOT / "data/pilot_dry_run/accepted.jsonl").read_text().splitlines() if x.strip()]
v1_instruction_rows = [json.loads(x) for x in (ROOT / "data/synthetic_pilot_v1/instructions.jsonl").read_text().splitlines() if x.strip()]
v1_by_id = {r["candidate_id"]: r for r in v1_parent_rows}
v1_splits = {r["parent_candidate_id"]: r["split"] for r in v1_instruction_rows}

reserved_families = set(HELD_OUT_TASK_FAMILIES)
reserved_paths = sorted({p for x in HELD_OUT_TASK_FAMILIES.values() for p in x["reserved_paths"]})
reserved_symbols = sorted({s for x in HELD_OUT_TASK_FAMILIES.values() for s in x["reserved_symbols"]})
heldout_results = []
for row in rows:
    seed = row["seed"]
    instruction = seed["developer_prompt"]
    rationale = seed["architectural_explanation"]
    files = seed["exact_answer_files"]
    all_text = "\n".join([seed["task_family"], *seed["source_paths"], *files.keys(), instruction, rationale, *files.values()])
    identifiers = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", all_text))
    hits = {
        "family_ids": sorted(reserved_families.intersection(identifiers)),
        "reserved_paths": [p for p in reserved_paths if p in all_text],
        "reserved_symbols": sorted(set(reserved_symbols).intersection(identifiers)),
    }
    heldout_results.append({"candidate_id": seed["candidate_id"], "split": row["split"], "hits": hits, "clean": not any(hits.values())})

v2_family_split = {}
v2_path_split = {}
v2_answer_split = {}
v2_instruction_split = {}
cross_batch = []
v2_internal_duplicates = []
for index, row in enumerate(rows):
    left = row["seed"]
    for other_row in rows[index + 1 :]:
        right = other_row["seed"]
        duplicate = {
            "same_family": left["task_family"] == right["task_family"],
            "same_source_path": bool(set(left["source_paths"]) & set(right["source_paths"])),
            "same_normalized_answer": answer_digest(left["exact_answer_files"]) == answer_digest(right["exact_answer_files"]),
            "same_instruction": normalized(left["developer_prompt"]) == normalized(right["developer_prompt"]),
        }
        if any(duplicate.values()):
            v2_internal_duplicates.append({"candidate_id": left["candidate_id"], "other_candidate_id": right["candidate_id"], **duplicate})
for row in rows:
    seed, split = row["seed"], row["split"]
    v2_family_split[seed["task_family"]] = split
    for path in seed["source_paths"]:
        v2_path_split[path] = split
    v2_answer_split[answer_digest(seed["exact_answer_files"])] = split
    v2_instruction_split[normalized(seed["developer_prompt"])] = split
    for pid, old in v1_by_id.items():
        old_split = v1_splits.get(pid, "unassigned_no_instruction_row")
        common_sources = sorted(set(seed["source_paths"]) & set(old["source_paths"]))
        same_family = seed["task_family"] == old["task_family"]
        same_answer = answer_digest(seed["exact_answer_files"]) == answer_digest(old["exact_answer_files"])
        same_instruction = normalized(seed["developer_prompt"]) == normalized(old["developer_prompt"])
        violates = bool(common_sources or same_family or same_answer or same_instruction)
        if violates:
            cross_batch.append({"candidate_id": seed["candidate_id"], "v1_candidate_id": pid, "v1_split": old_split,
                                "common_sources": common_sources, "same_family": same_family,
                                "same_normalized_answer": same_answer, "same_instruction": same_instruction})

for row in rows:
    seed = row["seed"]
    if row["split"] == "train":
        for pid, split in v1_splits.items():
            if split in ("validation", "test"):
                old = v1_by_id[pid]
                if seed["task_family"] == old["task_family"] or set(seed["source_paths"]) & set(old["source_paths"]) or answer_digest(seed["exact_answer_files"]) == answer_digest(old["exact_answer_files"]) or normalized(seed["developer_prompt"]) == normalized(next(r["instruction"] for r in v1_instruction_rows if r["parent_candidate_id"] == pid)):
                    cross_batch.append({"candidate_id": seed["candidate_id"], "v1_candidate_id": pid, "rule": "v1_validation_or_test_into_v2_train"})
    if row["split"] == "test":
        for pid, split in v1_splits.items():
            if split == "train":
                old = v1_by_id[pid]
                if seed["task_family"] == old["task_family"] or set(seed["source_paths"]) & set(old["source_paths"]) or answer_digest(seed["exact_answer_files"]) == answer_digest(old["exact_answer_files"]) or normalized(seed["developer_prompt"]) == normalized(next(r["instruction"] for r in v1_instruction_rows if r["parent_candidate_id"] == pid)):
                    cross_batch.append({"candidate_id": seed["candidate_id"], "v1_candidate_id": pid, "rule": "v2_test_into_v1_train"})

v1_answer_texts = [content for r in v1_by_id.values() for content in r["exact_answer_files"].values()]
reference_paths = sorted({p for row in rows for p in row["seed"]["source_paths"]})
similarities = []
for row in rows:
    for fname, text in row["seed"]["exact_answer_files"].items():
        best = max((difflib.SequenceMatcher(None, normalized(text), normalized(other)).ratio() for other in v1_answer_texts), default=0.0)
        similarities.append({"candidate_id": row["seed"]["candidate_id"], "answer_file": fname, "best_v1_answer_similarity": round(best, 4)})

result = {
    "heldout_any_identifier_and_path_scan": heldout_results,
    "cross_batch_split_overlap_violations": cross_batch,
    "within_v2_duplicate_violations": v2_internal_duplicates,
    "source_path_families_splits": {"v2": v2_path_split, "v1": {p: v1_splits.get(r["candidate_id"], "unassigned_no_instruction_row") for r in v1_by_id.values() for p in r["source_paths"]}},
    "answer_similarity_vs_v1": similarities,
    "all_checks_pass": all(x["clean"] for x in heldout_results) and not cross_batch and not v2_internal_duplicates,
}
(RUN / "cross_batch_checks.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
