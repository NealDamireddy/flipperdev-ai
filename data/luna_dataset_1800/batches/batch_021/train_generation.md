# Batch 021 TRAIN behavior repairs

Two targeted repairs reuse accepted source-grounded applications whose exact accepted answers had independent pinned-library host runtime assertion failures. Each task presents the complete pre-fix app, the actual concise assertion diagnostic, and the behavior contract. The correction answer files exactly match the currently accepted parent release answers; the dataset rows are behavior-error repairs, not compiler repairs.

No firmware source, accepted release, or prior candidate was modified. No SDK build was run. Native generator runtime identity is the observed CODEX_THREAD_ID `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.

- `b021_train_repair_b004_train_str_04` repairs `b004_train_str_04`: Replace count 3 removed only three bytes, producing ABQ3-Z rather than ABQ-Z. Actual corrected host status: `{'passed': 1, 'runtime_failed': 0, 'timeout': 0, 'compile_failed': 0, 'compile_timeout': 0, 'unsupported': 0, 'invalid_input': 0}`.
- `b021_train_repair_b005_train_args_01` repairs `b005_train_args_01`: args_read_duration parses but does not consume the argument string, so the empty-input postcondition fails. Actual corrected host status: `{'passed': 1, 'runtime_failed': 0, 'timeout': 0, 'compile_failed': 0, 'compile_timeout': 0, 'unsupported': 0, 'invalid_input': 0}`.

Detailed byte hashes and report paths are in `train_scratch/evidence.json`.
