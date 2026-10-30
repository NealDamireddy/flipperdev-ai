# Synthetic batch v2 independent verification report

Run identifier: run_20261029T081254Z  
Review started: 2026-10-29 08:12:54 UTC  
Build evidence started: 2026-10-29 08:13:54 UTC  
Status: COMPLETE — two accepted, one rejected; retained exporter inputs are available in the batch directory.

## Results

| Candidate | Assigned split | Fresh pinned build | Static behavior/resource review | Verdict |
|---|---|---:|---|---|
| v2_string_builder | train | Pass; 0 errors; FAP SHA-256 `73dc8ac945374ebacec54b9fe7b30637af5449f5e3b8ed77dcea6347faa1b296` | Pass: exact ASCII string and byte length, reset-to-empty checks, and free on success | Accepted |
| v2_semaphore_capacity | validation | Pass; 0 errors; FAP SHA-256 `902dac463287af57faeba8846eaaab1fc92475e6133e31cff4db49f1472b2688` | Pass: zero-time acquire outcomes, count transitions, full-capacity release failure, and free match pinned semantics | Accepted |
| v2_event_flag_lifecycle | test | Pass; 0 errors; FAP SHA-256 `6c941d986c3b2e04954dd9f7d04d80ee6d1f8739d96d83549cc8693e12b54c0e` | Fail: `furi_event_flag_clear` returns the flags **before** clearing. With requested bits `0x3`, it returns `0x3`, while the candidate asserts the return equals `0x2`. That `furi_check` aborts before the following getter can verify the remaining state. | Rejected |

The event flag finding is grounded in the pinned implementation at `Momentum-Firmware/furi/core/event_flag.c`: `furi_event_flag_clear` returns `xEventGroupClearBits`'s pre-clear value, and the source comment states “Return event flags before clearing.” The subsequent `furi_event_flag_get` assertion correctly checks the post-clear state, but cannot be reached because the preceding assertion is false. Error-valued event flag returns also carry the high error bit; the candidate's requested-bit mask for `0x3` does not treat the resource error (`0xFFFFFFFD`) as a successful full match.

## Verification evidence

- The standard `verify_and_build_candidate_record` pipeline passed all of its gates for the three seeds, including provenance, approved license, held-out checker, API audit, truncation, build, resource diagnostics, and deduplication. Its original results are retained separately in `standard_gate_records.json`. The independent static behavior check overrules the pipeline's acceptance for the event flag row.
- All three exact candidate apps were independently built in retained, separate workspaces with `compile_app` against the pinned local SDK. Source hashes, build times, return codes, diagnostics, FAP hashes/sizes, and complete stdout/stderr logs are in `fresh_builds.json`, `logs/`, and `workspaces/`.
- The pinned firmware commit is `d3f89dfe2ef6b01839201598e9be1590cba80322`, API version 87.1, pin version 1. The local SDK ZIP hash is captured in each candidate build record and compared with the configured pin.
- One deliberately syntax-broken control failed compilation with compiler errors and no FAP (`negative_control_syntax_error`), confirming failed builds do not reuse the successful candidates' artifacts.
- Strict held-out scanning across each complete candidate family, source paths, answer paths, prompt, rationale, and code found no blocked family IDs, reserved paths, or reserved symbols. Cross-batch checks found no family, source-path, normalized answer, or normalized instruction overlap. V1 validation/test assignments did not appear in v2 train; v2 test did not overlap v1 training material. The within-v2 duplicate scan also passed. Details are in `cross_batch_checks.json`.
- The accepted/rejected records and instruction rows passed the existing `synthetic_dataset.build_dataset` validation. It reports one train row, one validation row, and zero test rows because the only test candidate was rejected. The instruction rows preserve their assigned splits, generator metadata, exact developer prompts, and seed architectural explanations as rationale.
- No FAP/ARM binary was executed. Build success establishes compilation only; no on-device or runtime assertion behavior is claimed. This remains a diagnostic split: the source APIs may be present in the RAG corpus, so it is not untouched confirmatory evaluation.

## Export inputs

- `data/synthetic_batch_v2/accepted.jsonl`: 2 accepted `PilotCandidateRecord` rows.
- `data/synthetic_batch_v2/rejected.jsonl`: 1 rejected `PilotCandidateRecord` row with the static failure reason.
- `data/synthetic_batch_v2/instructions.jsonl`: 2 exporter-schema instruction rows, preserving train and validation assignments.

The original generator input `candidates.jsonl` is preserved unchanged. The retained run directory holds the complete independent evidence and original standard gate verdicts.
