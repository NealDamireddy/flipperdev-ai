# Synthetic batch v2 revision 2 verification

Run: `run_20261029T081642Z`  
Started: 2026-10-29 08:16:42 UTC  
Corrected-candidate independent verification: 2026-10-29 08:17:26–08:17:28 UTC  
Status: COMPLETE — final batch has 3 accepted records, 0 rejected records, and 3 exporter instruction rows.

## Revision lineage

`candidates_revision2.jsonl` contains the same three candidate IDs as the original input. The `v2_string_builder` and `v2_semaphore_capacity` rows are byte-identical to the original JSONL rows and were reused with their prior accepted evidence. Only `v2_event_flag_lifecycle` changed.

The first run accepted 2 and rejected 1. Its event flag rejection was caused by asserting that `furi_event_flag_clear` returned the post-clear bits. Revision 2 now checks that the call returns the full pre-clear mask (`0x3`) and then uses `furi_event_flag_get` to verify the remaining bit (`0x2`). This matches the pinned source, which returns the flags before clearing.

## Changed candidate review

- Standard provenance, license, held-out, truncation, SDK API, deduplication, build, and resource gates passed. The prior accepted records were included in the deduplication set.
- Strict scan of the corrected family, source paths, answer paths, prompt, rationale, and code found no held-out family IDs, reserved paths, or reserved symbols.
- Cross-batch checks against v1 and unchanged v2 records found no family, source-path, normalized answer, or normalized instruction collision.
- The corrected candidate compiled in a new workspace against Momentum commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, API version 87.1, pin version 1. The downloaded SDK ZIP hash matched the configured SHA-256.
- Fresh FAP: `dist/v2_event_flag_lifecycle.fap`, 1,228 bytes, SHA-256 `2b380976ba9b3ff6d000846859086f1ab1c17d150a8cb7845126681e8ff05eaa`.
- Corrected source hashes are recorded in `revision_comparison.json` and `event_flag_fresh_build.json`: `main.c` is `3242573f1381b034d74ad7a19e9a70560aa532743668f50d8d29bf7dee210f9b`; `application.fam` is `16aac290fd85bda52817f36e135a9f3ad5a2a92ebdb1426f5abe760174fdcb62`. The accepted parent record is bound to those exact answer files.
- Complete build stdout/stderr, diagnostics, workspace contents, and FAP evidence are retained under this run directory. No FAP/ARM program was executed; compilation does not establish runtime or device behavior.

## Final export

The new inputs are under `data/synthetic_batch_v2/revision2/`: 3 accepted parents, 0 rejected, and 3 instruction rows with the original train/validation/test split assignments. The existing exporter successfully generated `data/synthetic_batch_v2/revision2/export/` with one row per split. The original batch inputs and first-run evidence remain unchanged. The earlier negative-control result is retained in the first-run evidence and was not repeated.

This remains a diagnostic split; sources may be present in RAG and this is not untouched confirmatory evaluation.
