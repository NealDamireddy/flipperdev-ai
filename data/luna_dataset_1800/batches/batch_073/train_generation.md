# Batch 073 authoring report

Candidate JSONL SHA-256: `f5e7783253ccf53a517811d3b58eb34d1426c2c6aa696b5a2cdeb30d4e099230`. Four standalone TRAIN utility apps were authored as new functional outcomes; each includes complete `application.fam` and C source, with pinned-source/license metadata.

## Novelty cards

1. `b073_train_bounded_shell_tokenizer` tokenizes quoted/escaped diagnostic commands into a bounded argument vector and publishes atomically. This is distinct from B065's CSV quoting grammar: shell-style tokens use whitespace delimiters, quote contexts, and one-byte escapes, not comma-separated fields.
2. `b073_train_bounded_expression_evaluator` evaluates bounded arithmetic with precedence, parentheses, division checks, and intermediate int32 overflow rejection using pinned strint for literal conversion. No selected app evaluates arithmetic expressions.
3. `b073_train_owned_simple_array_undo_redo` stores owned setting snapshots in SimpleArray, implements cursor-based undo/redo, and invalidates redo history on a new branch. This is distinct from B054 membership transactions and the selected B067 interval/event tables.
4. `b073_train_rate_limited_event_aggregation` transactionally aggregates timestamped event keys in an owned SimpleArray table with a 10-second per-key policy and per-severity emitted/suppressed counts. This differs from B067's log filter, which selects existing lines by time/severity without stateful throttling or aggregation.

## Verification

RawCandidateSeed schema and unique-ID checks passed 4/4. Actual pinned-source host executions passed 4/4. The tokenizer and expression evaluator report is `data/luna_dataset_1800/host_oracle_trial/b073_memory_apps_r1/report.json` SHA-256 `a016a0f5bf90d02bfbf87cc6167e0c889b0937200044fff9b589474ec229baa2`. The owned history and event aggregator report is `data/luna_dataset_1800/host_oracle_trial/b073_array_apps_r2/report.json` SHA-256 `de2e690726565d0f7f6e18116e6e7d088bbc50bf1b3f3276cb7abca7445832bf`. The SimpleArray run uses the documented calloc zero-fill allocator adapter and actual pinned SimpleArray/FuriString implementation. No firmware SDK build or device behavior is claimed.

All source bindings retain TRAIN families, pinned commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, and GPL-3.0 attribution. Native author metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.

## Revision 2 event timestamp and initializer correction

Immutable `train_candidates_revision2.jsonl`, SHA-256 `79e510ca9ebacde79cc74cb9459c35830a4685117554f4d093581aa474f16e40`. Only the rate aggregator changed: all nested aggregate fields have explicit initializers; persisted per-key timestamps are checked before subtraction so stale events from a later batch fail transactionally rather than wrapping; tests cover stale-batch rollback and a valid t=31 event. Schema validation passed 4/4 and the other three candidate rows are unchanged. Exact SimpleArray app host run report `data/luna_dataset_1800/host_oracle_trial/b073_array_apps_r3/report.json` SHA-256 `5f2746a0924ca987261fc0f4a81dda82111ce9f23a4e97a880c1318374749179`.
