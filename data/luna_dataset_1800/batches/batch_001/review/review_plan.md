# Batch 001 independent review plan

## Scope and boundaries

- Reviewer: this separate Luna review session; generator is the native-Luna author session recorded in candidate metadata.
- Review only `train_candidates.jsonl` (target 36) and `holdout_candidates.jsonl` (target 12), once the host declares both final and ready. Do not inspect partial candidate files.
- Write only this review folder and `batch001/reviews.jsonl`. Preserve rejected candidate evidence; never repair candidate code.
- No Qwen, other model/API/config, scaling, commits, or concurrent compiler/SDK builds. Wait for host readiness before compiling serially through the pipeline.

## Acceptance procedure per actual row

1. Confirm final candidate identity, split, family, author/generator session, prompt, exact answer files, provenance, and candidate source metadata. Compare each candidate family with the registry assignment; keep each family wholly within its registered split.
2. Independently inspect the prompt and exact code against the pinned firmware API semantics and relevant implementation. Check required API signatures/return behavior, ownership and allocation lifetimes, cleanup on all paths, bounds/error behavior, and whether the requested app behavior is actually implemented. Treat compiler success as only a build gate, not runtime evidence.
3. Check the manifest and pinned source/license attribution for every source used; record exact source-path-to-manifest-digest bindings. Missing, mismatched, or unclear evidence is a rejection.
4. Check substantive distinctness against the other candidates in this batch and prior exports (v1 and v2): require a distinct behavior or repair scenario. Reject numeric/constant swaps and prompt/code paraphrases used as quota filler.
5. Preserve review evidence per candidate with the inspected prompt and exact code hashes, API/lifecycle reasoning, distinctness comparison, source/license references, and a clear accepted/rejected conclusion. Do not alter authored artifacts.
6. For every actual candidate row, append one receipt to `reviews.jsonl`. Compute `answer_sha256` from `exact_answer_files` serialized as UTF-8 JSON with sorted keys, compact separators `(',', ':')`, and `ensure_ascii=False`. Use this session as reviewer, distinct from the author session. Include reasons, relative evidence path and evidence-file SHA-256, and source bindings. Rejections retain evidence and reasons.
7. Once host marks the run prepared, compile serially through the existing pipeline replay/resume. The pipeline owns fresh isolated compilation, provenance/license/SDK/split gates, and review export. Do not accept a candidate that fails an automated gate. Do not claim execution or device behavior.

## Batch-level checks

- Account for every candidate actually present in the finalized files; report accepted/rejected counts against 36 train and 12 holdout targets, without inferring acceptance from counts.
- Ensure all families map exactly to `data/luna_dataset_1800/family_registry.json`; registered validation/test families remain assigned to their declared splits, and no family crosses splits.
- Include configured prior exports in cross-batch leakage and distinctness review.
- If readiness, artifacts, semantic evidence, provenance, license attribution, or split assignment is missing or doubtful, preserve evidence and reject; communicate the blocker to the host.
