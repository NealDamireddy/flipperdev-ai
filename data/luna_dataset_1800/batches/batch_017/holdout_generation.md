# Batch 017 holdout authoring report

## Scope

Authored five validation examples for the registered `v2_furi_semaphore_capacity` family. Each candidate uses semaphores as the target API and bounded `FuriThread` workers as incidental support. The workflows cover a single-slot producer/consumer transfer, a request/acknowledgement rendezvous, a counting-semaphore completion fan-in, a binary-semaphore protected shared counter, and a two-permit resource handoff. They are separate synchronization patterns rather than capacity-number variants.

All examples use finite worker callbacks, deterministic semaphore handoffs, and join every worker before freeing its context, thread, or semaphore. They make no fairness or timing assertions and use no hardware. Every thread start follows worker and semaphore initialization. `FuriWaitForever` is used only where a matching handoff in the entry point guarantees progress. Worker result slots are distinct or protected by the target semaphore.

## Pinned source and support provenance

- Target: Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0.
- Target source paths and exact blob/SHA-256 bindings are copied from the frozen accepted semaphore seed: `furi/core/semaphore.h` and `furi/core/semaphore.c`.
- Supporting thread APIs are documented separately in `supporting_dependencies.json`; their source paths are `furi/core/thread.h`, `furi/core/thread.c`, and `furi/core/base.h`. The file records each pinned Git blob, SHA-256, GPL-3.0 license, F7 SDK export signature, and the `FuriWaitForever` definition. Thread support is not assigned a target family.
- Native author provenance: `gpt-6-luna`, medium effort, `native_agent_authored`, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`.

## Review notes

The public thread declarations and implementations were read at the pinned commit. `furi_thread_join` waits for the callback to return; `furi_thread_free` requires a stopped, joined non-service thread. All calls used by the examples, including `furi_thread_get_return_code`, are marked exported in the pinned F7 `api_symbols.csv`. Semaphore implementation establishes that acquire/release tokens are consumed and returned synchronously, and zero-time acquisition is avoided for the worker handoff paths except where the main app owns known available pool permits.

No SDK build was run and no firmware source was changed. Candidates are submitted for independent review; this report does not claim build or acceptance status.
