# Batch 006 holdout authoring notes

- Read actual pinned sources: `furi/core/semaphore.{h,c}`, `furi/core/event_flag.{h,c}`, `lib/toolbox/bit_buffer.{h,c}`, and `lib/toolbox/colors.{h,c}` under `Momentum-Firmware/`.
- BitBuffer parity input is LSB-first. The exact 18-bit sequence `{0xA5,0x79,0x00}` encodes payload bytes `0xA5,0x3C` and parity bits 1,0. Its copy-with-parity implementation stores parity separately.
- `bit_buffer_copy` copies rounded payload bytes and logical `size_bits`, but does not copy parity metadata. `append_right`'s start index is a byte offset. `write_bytes` copies exactly `get_size_bytes()` bytes via `memcpy`, preserves stored bits beyond logical size, and returns `void`.
- Semaphore acquisition with timeout zero returns `FuriStatusErrorResource` on empty; compositions make no timing or thread assumptions.
- EventFlag task-mode set returns the event-group state after set absent waiters. Successful wait returns the full pre-clear snapshot; WaitAll checks the requested mask, while NoClear preserves state.
- Color expected values were derived from integer operations and branches in the pinned implementation, including uint8 conversion of the negative red-max hue quotient.
- Source manifest values are copied from existing frozen family seeds and include every target family in composition rows. Existing batch rows were only read for duplicate avoidance.
- `author.py` is a serialization helper for these rows. Candidate files are review-pending and have not been compiled or self-accepted.
