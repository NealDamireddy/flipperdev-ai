# Batch 040 feature-extension pilot

Five feature extensions were authored against the current selected export `export_auto_dbf78af8f5dcf414` (accepted count 440; manifest SHA `6b779b60ac9d1a875631e06eaccf91051d68263366ac2307447ba23763930ff0`). Each prompt contains the complete accepted parent FAM and C file, and each row stores that original in `base_files`, the accepted parent ID, a transformation description, and a new complete answer preserving the parent app identity and behavior. All parents remain TRAIN and use the same registered source family and source bindings.

| Candidate | Parent | Added behavior |
|---|---|---|
| `b040_train_extend_array_hysteresis` | `b024_train_array_04` | The parent sorts five calibration thresholds and classifies 37 into band 3. The new function uses a previous band and a 2-unit entry/exit deadband to prevent chatter; it preserves the parent’s sorted-table and sample checks and tests both sides of the same boundary plus endpoints. |
| `b040_train_extend_path_guarded_join` | `b002_train_path_05` | The extension validates path components before applying the pinned `path_append` helper to a clone, then commits only for a relative traversal-free suffix. It preserves the parent’s slash-normalization example and checks that three unsafe suffix forms do not alter the output. |
| `b040_train_extend_property_upsert_table` | `b032_train_property_copy_reusable_buffers` | Extend the copied-property example into a fixed-capacity keyed collector with in-place replacement and last-batch counting; retain the original callback snapshots. |
| `b040_train_extend_args_profile_options` | `b002_train_args_03` | Add an all-or-nothing parser for two required unique profile options; reject duplicate/unknown keys, invalid decimal bounds, incomplete values, and unterminated quoting without committing partial settings. |
| `b040_train_extend_string_token_redaction` | `b001_train_str_05` | Add a bounded structured key/value redaction pass with exact-key matching, repeated-field handling, and atomic output replacement after full record validation. |

## Verification

The actual pinned-source host runner built and ran the four memory-only pairs (parent plus extension) against the exact pinned String, Args, Path, and Property implementations. All eight passed. The SimpleArray pair was built with the actual pinned SimpleArray and FuriString source and ran with the documented allocator-only zero-fill wrapper; both parent and extension passed. This is not a firmware SDK or device runtime result.

- `memory_pairs`: `data/luna_dataset_1800/host_oracle_trial/batch040_memory_pairs_r2/report.json` SHA-256 `0a331891d035c4864dec5406187a1cb8d16c2b268d99fd58770bc63783549c7d`; statuses `{'passed': 8, 'runtime_failed': 0, 'timeout': 0, 'compile_failed': 0, 'compile_timeout': 0, 'unsupported': 0, 'invalid_input': 0}`.
- `simple_array_pair`: `data/luna_dataset_1800/host_oracle_trial/batch040_array_pair/report.json` SHA-256 `dde65a6e8641256f3530d22ab52d6bbbc42da75036a5f3ed41d6af3b93f75078`; statuses `{'passed': 2}`.

Pinned source hashes for every row matched the corpus manifest and local firmware checkout. No SDK build was run by the author; independent reviewers own fresh SDK verification. The actual author session is `01a1894c-a0f5-72f0-a65a-ce26afdba55a` (`gpt-6-luna`, medium), as recorded in `ready.json`. No external model API was used.
