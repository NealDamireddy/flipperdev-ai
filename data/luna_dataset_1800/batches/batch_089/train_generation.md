# Batch 089 authoring report

Candidate JSONL SHA-256: `0a92bc9085ca3bfb9b0a1773c1fb7b2c7e533beb8678f19c93bdb69d3ce54af6`. 2 complete TRAIN worker apps were authored.

## Novelty cards

1. `b089_train_worker_drain_close_accounting` — A worker gives every accepted job exactly one terminal success/error and acknowledges CLOSE only after draining earlier jobs. The reducer handles results by ID and rejects duplicates. B083 has a single END marker for a producer stream; it does not account for per-job terminal outcomes before shutdown, and B085 covers whole-batch atomic failure instead.
2. `b089_train_worker_prepare_abort_commit` — The worker stages a valid proposal, acknowledges PREPARED without changing committed state, preserves state on ABORT, and changes it only after matching COMMIT. B085’s worker validates a malformed batch before publishing any output; it has no prepare/decision/abort handshake or successful commit transition.

## Source and protocol checks

Each row combines only registered TRAIN sources `furi/core/thread.c/.h` and `furi/core/message_queue.c/.h`, pinned to Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Git blob IDs and SHA-256 values were checked against that exact commit. Thread callbacks are finite ordinary workers, configured before start; every context/queue remains live until join. Workers are joined before queue teardown. Request/response or bounded fixtures determine all worker commands; no scheduling order, wall-clock delay, arbitrary timeout, service-thread, thread flag, event flag, semaphore, or StreamBuffer behavior is used. The buffer-pool card keeps caller-owned bytes alive and unchanged while their slot is submitted; release is generation-matched.

## Reducer-model tests

The exact pure reducers/state transitions were extracted from these answers, compiled with `cc -std=c11 -Wall -Wextra -Werror`, and passed 2/2 model runs. Evidence: `data/luna_dataset_1800/host_oracle_trial/b087_b089_protocol_models/report.json` SHA-256 `f8a0ce309e40d787bbdaf0b068c8545f7cccd9f800f468a2505b76f1916c8b2d`. These are reducer-only checks; no FuriThread/FuriMessageQueue or RTOS behavior was simulated. Fresh SDK builds and independent source/lifecycle review remain required.

RawCandidateSeed validation passed 2/2; candidate IDs are unique against selected TRAIN and sibling batch candidates. Native metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. Current authoring snapshot: export `export_auto_eb8f0be865b54a2c`, accepted 553.
