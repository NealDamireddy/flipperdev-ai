# Batch 038 novelty cards

Prior-data comparison used current selected export `export_auto_c2d9afb60aacde7f` with 426 accepted rows and the current pending batch list. Its 63 TRAIN rows binding `furi/core/thread.c` are GUI apps whose Thread use is incidental app-loop plumbing; a scan found no accepted answer directly calling `furi_thread_alloc`, `furi_thread_alloc_ex`, `furi_thread_set_callback`, or `furi_thread_join`. Therefore the closest existing behavior is GUI lifecycle wiring, not direct worker lifecycle. Candidate comparisons below focus on what each task teaches beyond that support use.

- **window_stats** — No close direct worker parent. Adds a finite one-thread scan that publishes four distinct calculated outputs, with a joined return-code check.
- **dual_audit** — No close direct worker parent. Adds two separately configured independent worker instances started as a batch before either join; avoids shared state and verifies both results.
- **handle_reuse** — No close direct worker parent. Adds safe reuse of one handle across two different callback/context pairs, including a stopped-only priority/name update.
- **state_trace** — No close direct worker parent. Adds ordered state callback observation tied to the actual Starting/Running/Stopping transition path, and verifies final Stopped after join.
- **priority_probe** — No close direct worker parent. Demonstrates configured stopped-state priority being observed from inside the executing worker and used in its result status.
- **atomic_validate** — No close direct worker parent. Adds transactional worker publication: complete-valid output commits, malformed input returns a distinct status while preserving prior sentinels; handle context is changed only after join.

These scenarios are not parameter variants: they cover output aggregation, independent two-worker orchestration, sequential handle reconfiguration, transition observation, priority verification, and atomic validation/result publication.
