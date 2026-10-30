# Batch 001 holdout generation

Authored natively in the current Luna session (`gpt-6-luna`, medium; thread `01a1894c-d5ec-71e3-b62a-5a5886052e9c`). No Qwen model or teacher/model API was used. This batch contains six validation cases for frozen family `v2_furi_semaphore_capacity` and six test cases for frozen family `v2_furi_event_flag_lifecycle`. The registry's families, pinned source sets, split assignments, and pinned commit remain unchanged.

All twelve rows have a substantive task prompt, rationale, complete `main.c` and `application.fam` seed answer, and unique scenario label. The entrypoints use `int32_t(void*)`, check allocation, avoid GUI/task-thread behavior and timing-dependent assertions, and free allocated objects on successful completion. Cases are deterministic and rely on zero-time semaphore/event waits only.

## Source grounding and provenance

Every seed inherits the pinned corpus provenance from the corresponding v2 source record: Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0, pin version 1, bucket B, task category `furi_hal_api_usage`. Frozen header/implementation paths and source hashes are copied into each seed. Relevant implementation details inspected directly:

- `furi/core/semaphore.h` and `.c`: initial count must not exceed positive maximum; max count 1 selects the binary semaphore path; timeout-zero failure returns `FuriStatusErrorResource`; release at capacity returns resource error; count and available-space accessors report separate complementary state.
- `furi/core/event_flag.h` and `.c`: wait-any and wait-all options, timeout-zero error behavior, optional no-clear behavior, set accumulation, and `furi_event_flag_clear` returning the flags before clearing.

## Scenario map

### Validation: semaphore

1. `b001_val_semaphore_01`: count and free-space complement through acquire/release.
2. `b001_val_semaphore_02`: empty-start producer-first release/acquire lifecycle.
3. `b001_val_semaphore_03`: binary semaphore token redeposit and duplicate-release boundary.
4. `b001_val_semaphore_04`: prefilled-at-capacity initialization and draining.
5. `b001_val_semaphore_05`: empty acquire failure preserves state, then recovers after release.
6. `b001_val_semaphore_06`: full release failure preserves state and succeeds after capacity is freed.

### Test: event flags

1. `b001_test_eventflag_01`: wait-any with default clearing, retaining an unrelated bit.
2. `b001_test_eventflag_02`: incomplete zero-time wait-all error, retained partial mask, then successful complete wait with no-clear.
3. `b001_test_eventflag_03`: empty wait-any error, then no-clear observation of one matching bit.
4. `b001_test_eventflag_04`: partial clear returns full pre-clear snapshot, followed by a second clear.
5. `b001_test_eventflag_05`: successful default wait-all clears requested bits and preserves an unrelated bit.
6. `b001_test_eventflag_06`: successive disjoint set accumulation and partial clear snapshot.

These are candidate seeds for independent review only. No compile, self-acceptance, training, or upstream contribution was performed.
