# Batch 083 authoring report

Candidate JSONL SHA-256: `cc89c13734c13bd865eba95b8cf9a1944bb20a31f0ac3b3e28f3a84827cdab08`. 3 complete TRAIN worker apps were authored.

## Novelty cards

1. `b083_train_worker_generation_correlated_reply` — A three-request reply worker uses both generation and item ID for correlation. It ignores a prior-generation reply and a same-generation wrong-key reply before accepting the current result; no earlier selected worker app tested request/reply correlation over MessageQueue.
2. `b083_train_worker_chunk_cancel_ack` — A one-slot command/event handshake lets the app authorize exactly two chunks, then send cancellation while the worker is waiting at the next boundary. The worker acknowledges completed work before returning; this is a cooperative finite protocol, not asynchronous forced stop.
3. `b083_train_worker_batch_end_marker` — A finite producer sends four sequenced records plus a typed END marker into a queue sized for the entire batch. The consumer counts and aggregates until END, then joins and verifies empty teardown; earlier queue examples cover FIFO and reorder but not an explicit terminal batch contract with a bounded worker.

## Source and lifecycle review

Each row combines only registered TRAIN `train_thread_worker_lifecycle` sources (`furi/core/thread.c/.h`) with registered TRAIN `scale_message_queue` sources (`furi/core/message_queue.c/.h`), pinned to Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Source hashes were copied from selected accepted API-bound rows. No mutex was needed. Workers are ordinary finite threads, configured before start, and return. The app owns each callback context and keeps it alive through `furi_thread_join`; queue buffers are freed only after join and drain. Zero-timeout puts are used only when fixtures/capacity prove space or when resource-full means an optional progress event was dropped; blocking final/handshake gets have a finite producer/consumer protocol. No timing, timeout, forced-stop, service-thread, EventFlag, Semaphore, or StreamBuffer behavior is tested or claimed.

## Protocol-model checks

The exact pure reducer/helper functions were extracted from candidate sources, compiled with `cc -std=c11 -Wall -Wextra -Werror`, and passed for this batch: 3/3 models. Shared evidence report: `data/luna_dataset_1800/host_oracle_trial/b083_b085_protocol_models/report.json` SHA-256 `317171e93979a0321e54d0a1467d87efb9285aedd2ac3ae44311bb12f9ed5d64`. The evidence explicitly excludes FuriThread/FuriMessageQueue/RTOS simulation; fresh F7 SDK build and independent source/lifecycle review remain required.

RawCandidateSeed schema and unique IDs passed for all rows. Native generator metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. Selection snapshot: export `export_auto_d508846a0db09974`, accepted 544.
