# Batch 038 TRAIN worker lifecycle candidates

This batch has six complete external apps targeting the newly registered `train_thread_worker_lifecycle` family. It is grounded in pinned `Momentum-Firmware` Thread source at commit `d3f89dfe2ef6b01839201598e9be1590cba80322` (`furi/core/thread.c`, `.h`; GPL-3.0). Local source hashes were checked against the pinned corpus manifest. The selected export `export_auto_c2d9afb60aacde7f` (manifest SHA `b0517c3a6f1c2385de30f8f740b87af24e04c6824bae38443b6018caa3a0f756`) has accepted GUI rows that include FuriThread only as app-loop support; it has no direct FuriThread lifecycle task family.

| Candidate | Distinct lifecycle behavior |
|---|---|
| `b038_train_worker_window_stats` | Configure, start and join a finite sample-window summarizer; validate published result structure and callback return code after join. |
| `b038_train_worker_dual_audit` | Start two independent finite workers before joining either; each owns a separate input/result context and both results are checked after their joins. |
| `b038_train_worker_handle_reuse` | Reuse one thread handle for two different jobs by changing callback, context, name, and priority only after the first join. |
| `b038_train_worker_state_trace` | Capture Starting, Running, and Stopping callbacks, then check terminal Stopped state after join; ignores the asynchronous Stopped notification to avoid racing cleanup. |
| `b038_train_worker_priority_probe` | Set Low while stopped; callback reads its own running priority, computes a nibble sum, and returns an explicit status. |
| `b038_train_worker_atomic_validate` | Decode a bounded command block into a staged array and publish only on full validity; reuse the stopped handle on malformed input and confirm sentinel output remains unchanged. |

All worker callbacks are finite, contexts remain alive through joins, thread configuration changes occur only in Stopped state, and each object is freed only after joining. No service threads, semaphore, event flag, stream buffer, signal-based cancellation, or timing-based state assertions are used. The state callback ignores the final `Stopped` notification because pinned implementation sets the state before invoking that callback; join plus `furi_thread_get_state()` provides the race-free terminal-state check.

The exact apps were not executed under a mock RTOS and no SDK build was run by the author. The independent reviewer owns fresh SDK builds and source review. No hardware/runtime result is claimed.

The author task is `/root/luna_production_train`. Native session metadata confirmed generator session `01a1894c-a0f5-72f0-a65a-ce26afdba55a` (the root task ID is separate).
