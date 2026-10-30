# Batch 087 authoring report

Candidate JSONL SHA-256: `ae00201ce9f1823e324ee280a56c751e69bd394076bfae47aa60cf9c3e6c2526`. 3 complete TRAIN worker apps were authored.

## Novelty cards

1. `b087_train_worker_retry_budget` — A request-specific one-retry state machine handles a deterministic transient→success sequence and a permanent failure despite remaining budget. B083 handles stale generations, not per-attempt retry budgeting or error-class decisions.
2. `b087_train_worker_buffer_slot_return` — The app transfers logical ownership of fixed byte-buffer slots, matches returns by slot+generation, and only then reuses a slot. The worker reads app-owned memory without freeing it; B083’s message batching and B038 workers do not model reusable buffer-slot leases.
3. `b087_train_worker_job_fanin_poison_per_worker` — Two workers receive one job and one worker-specific STOP marker each, then fan results/acks into a shared queue. The reducer accepts reverse result order by job ID. B038 dual-audit covers concurrent independent calculations, but not bounded per-worker command queues, stop markers, or ID-keyed fan-in.

## Source and protocol checks

Each row combines only registered TRAIN sources `furi/core/thread.c/.h` and `furi/core/message_queue.c/.h`, pinned to Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Git blob IDs and SHA-256 values were checked against that exact commit. Thread callbacks are finite ordinary workers, configured before start; every context/queue remains live until join. Workers are joined before queue teardown. Request/response or bounded fixtures determine all worker commands; no scheduling order, wall-clock delay, arbitrary timeout, service-thread, thread flag, event flag, semaphore, or StreamBuffer behavior is used. The buffer-pool card keeps caller-owned bytes alive and unchanged while their slot is submitted; release is generation-matched.

## Reducer-model tests

The exact pure reducers/state transitions were extracted from these answers, compiled with `cc -std=c11 -Wall -Wextra -Werror`, and passed 3/3 model runs. Evidence: `data/luna_dataset_1800/host_oracle_trial/b087_b089_protocol_models/report.json` SHA-256 `f8a0ce309e40d787bbdaf0b068c8545f7cccd9f800f468a2505b76f1916c8b2d`. These are reducer-only checks; no FuriThread/FuriMessageQueue or RTOS behavior was simulated. Fresh SDK builds and independent source/lifecycle review remain required.

RawCandidateSeed validation passed 3/3; candidate IDs are unique against selected TRAIN and sibling batch candidates. Native metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. Current authoring snapshot: export `export_auto_eb8f0be865b54a2c`, accepted 553.

## Immutable reviewer correction, revision 2

- Candidate `b087_train_worker_retry_budget`: renamed the local `SUCCESS` enumerator to `WORKER_REPLY_SUCCESS` at every use to avoid collision with the CMSIS symbol imported by the pinned SDK.
- Candidate `b087_train_worker_job_fanin_poison_per_worker`: changed queue and thread allocation to single call sites inside bounded loops, then separated joins, stopped-state/return-code checks, thread destruction, and input-queue destruction into explicit loops. Both workers are joined before any worker context or input queue is released; the shared output queue is drained before it is freed. This also makes static acquire/release counts explicit without weakening the lifecycle verifier.
- `b087_train_worker_buffer_slot_return` is byte-for-byte unchanged at the RawCandidateSeed level.
- Schema validation passed 3/3, IDs remain unique, and the three exact-source reducer checks passed with no RTOS execution simulated. Resource diagnostics on the revised fan-in C returned 0 findings. Firmware SDK build remains for the independent reviewer.
