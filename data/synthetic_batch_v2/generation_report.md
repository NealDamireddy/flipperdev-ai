# Synthetic batch v2 generation report

Generated exactly three original, small external C apps, one for each frozen assignment. Each candidate includes complete `main.c` and minimal `application.fam` files. The examples were authored for this batch; pinned Momentum source files were used only to ground API semantics and provenance.

| Candidate | Split | Family | Pinned source paths |
|---|---|---|---|
| `v2_string_builder` | train | `v2_furi_string_builder` | `furi/core/string.h`, `furi/core/string.c` |
| `v2_semaphore_capacity` | validation | `v2_furi_semaphore_capacity` | `furi/core/semaphore.h`, `furi/core/semaphore.c` |
| `v2_event_flag_lifecycle` | test | `v2_furi_event_flag_lifecycle` | `furi/core/event_flag.h`, `furi/core/event_flag.c` |

All source records use pinned Momentum commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, pin version 1, and license `GPL-3.0`. Manifest blob IDs and SHA-256 values are stored per source path in each seed. Semaphore status checks follow the pinned zero-time API behavior; the event-flag example uses wait-all plus no-clear and separately verifies explicit clearing.

Generator metadata records `gpt-6-luna`, medium effort, `native_agent_authored`, session ID `01a186b5-f309-7cd1-a7f6-b7d26939edf3`. Compilation and independent source/resource review have not been run by the generator.

## Revision 2

Created `candidates_revision2.jsonl` while preserving the original `candidates.jsonl`. The string and semaphore records are unchanged. The event-flag candidate now checks that `furi_event_flag_clear` returns the pre-clear flags (`requested`) and separately verifies the remaining bit with `furi_event_flag_get`. Its set, wait, and clear result checks use exact expected values so error statuses cannot satisfy masked-bit assertions. The generator metadata retains the original session ID. Independent compile and acceptance review are pending.
