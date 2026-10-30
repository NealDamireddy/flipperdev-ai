# Batch 085 authoring report

Candidate JSONL SHA-256: `064663a27fae40c80698ac266faad9f64d1be8c0585626ebcef5d05a55bea29e`. 2 complete TRAIN worker apps were authored.

## Novelty cards

1. `b085_train_worker_error_atomic_drain` — A worker privately stages a three-command batch and returns one terminal error for the invalid second command without publishing partial values. After join, the app drains the untouched third request and verifies sentinel output preservation. This goes beyond B038 worker-local atomic validation by testing queue-level error/result publication and cleanup.
2. `b085_train_worker_coalesced_progress_final` — Two bounded jobs emit best-effort progress using nonblocking queue puts but always publish unique final records using a blocking put. The app completes only after both finals, and the extracted reducer passes a final-only sequence, so dropped progress cannot decide completion. No previous accepted task coalesced advisory queue progress while preserving final delivery.

## Source and lifecycle review

Each row combines only registered TRAIN `train_thread_worker_lifecycle` sources (`furi/core/thread.c/.h`) with registered TRAIN `scale_message_queue` sources (`furi/core/message_queue.c/.h`), pinned to Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Source hashes were copied from selected accepted API-bound rows. No mutex was needed. Workers are ordinary finite threads, configured before start, and return. The app owns each callback context and keeps it alive through `furi_thread_join`; queue buffers are freed only after join and drain. Zero-timeout puts are used only when fixtures/capacity prove space or when resource-full means an optional progress event was dropped; blocking final/handshake gets have a finite producer/consumer protocol. No timing, timeout, forced-stop, service-thread, EventFlag, Semaphore, or StreamBuffer behavior is tested or claimed.

## Protocol-model checks

The exact pure reducer/helper functions were extracted from candidate sources, compiled with `cc -std=c11 -Wall -Wextra -Werror`, and passed for this batch: 2/2 models. Shared evidence report: `data/luna_dataset_1800/host_oracle_trial/b083_b085_protocol_models/report.json` SHA-256 `317171e93979a0321e54d0a1467d87efb9285aedd2ac3ae44311bb12f9ed5d64`. The evidence explicitly excludes FuriThread/FuriMessageQueue/RTOS simulation; fresh F7 SDK build and independent source/lifecycle review remain required.

RawCandidateSeed schema and unique IDs passed for all rows. Native generator metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. Selection snapshot: export `export_auto_d508846a0db09974`, accepted 544.
