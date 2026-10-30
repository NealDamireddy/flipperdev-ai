# Batch 044 authoring report

Authored five TRAIN examples for the newly registered `train_timer_one_shot_lifecycle` family. Candidate JSONL SHA-256: `b2e2c9e46ec61c129b94e2982083a5ab82bd6ec4463f853fb1823ddb216133e`.

## Source grounding

The rows bind only to the pinned Momentum-Firmware timer implementation and public header at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, license `GPL-3.0`. The source files were inspected read-only. `furi_timer_start` and `furi_timer_restart` validate ticks below `portMAX_DELAY` and queue FreeRTOS timer commands; `furi_timer_flush` places a barrier callback on the timer service and waits for it; `furi_timer_free` deletes the timer and flushes before freeing its instance. The message queue API used by callbacks is incidental app-thread notification plumbing, not the family target. Queue receive returns `FuriStatusErrorResource` when a zero-timeout read finds no item.

Pinned source hashes:

- `furi/core/timer.c`: `0c22d58eaa61caf198d7a8dd32b9c7a994b2b47ebdfee321e5727773fe6c2e47`
- `furi/core/timer.h`: `d72a37329cdc007158929eedca2593adfaf79890635f1caf1a9582e49ac9815e`

The exact source commit was confirmed in the local read-only checkout. No firmware source was changed. Generator metadata records native `gpt-6-luna`, medium effort, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`; root confirmed the session metadata maps to this worker task.

## Scenario coverage

The five rows cover completion delivery, cancellation with either zero or one pending callback result, stop/flush before reusing callback context for a new generation, restart replacing a pending one-shot interval, and two independent one-shot timers whose completion order is unspecified. Callback work is a nonblocking queue put; all callback contexts outlive `furi_timer_free`. The examples do not assume that stop prevents an in-flight callback and do not claim a wall-clock timing guarantee.

## Verification limits

No SDK build or host timer simulation was run. A timer mock would not establish timer-service ordering or liveness, so these examples are submitted for the independent pinned SDK/source review. No runtime timing behavior is claimed. Source syntax, candidate row count, IDs, metadata, hashes, and application entry-point/file pairing were checked locally.

At authoring time, selected export `export_auto_5f60fa244ea0cffe` had manifest SHA-256 `1d89dd524432eabd64006f3d9baca3541a40bec0239c94117febd5c51be8b316` and no `furi/core/timer.c` or `.h` bindings in TRAIN rows. Its file is an immutable snapshot; the reviewer should stage against the latest progress/export.
