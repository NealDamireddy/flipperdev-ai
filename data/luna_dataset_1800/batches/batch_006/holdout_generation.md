# Batch 006 holdout generation report

Authored natively with gpt-6-luna, medium effort, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`. This file contains the 18 root-approved existing-family assignments: eight validation rows and ten test rows. It excludes the two unapproved bit-buffer proposals and every optional proposed family. No registry entries, source code, frozen assignments, or benchmark reservations were changed.

Each row has a standalone C external-app entry point with a complete `application.fam`, a substantive task prompt and rationale, and provenance for the full set of targeted family source paths. The source commit is Momentum-Firmware `d3f89dfe2ef6b01839201598e9be1590cba80322`; source blob IDs and SHA-256 values are retained from the frozen family seeds. Licensing is GPL-3.0 as recorded by those seeds. The source files at that commit were inspected directly. No SDK build, compilation, or self-acceptance was performed; an independent reviewer must validate every row.

## Validation

- `b006_val_comp_01`: synchronous two-slot semaphore lease around two BitBuffer payloads, with reset-before-release lifecycle.
- `b006_val_comp_02`: failed zero-time acquire leaves a staged partial BitBuffer and semaphore count unchanged.
- `b006_val_bit_01`: decode exactly 18 LSB-first bits for two data bytes and two parity bits with `bit_buffer_copy_bytes_with_parity`.
- `b006_val_bit_02`: copy a 13-bit payload and demonstrate `bit_buffer_copy` leaves destination parity metadata unchanged.
- `b006_val_bit_03`: `bit_buffer_append_right` interprets its start index as a byte offset and appends to a byte-aligned prefix.
- `b006_val_bit_05`: mutate the final stored byte of a 13-bit buffer without changing logical size.
- `b006_val_bit_06`: verify reset clears payload, parity, and size, then reuse the buffer.
- `b006_val_bit_07`: verify `bit_buffer_write_bytes` copies rounded storage bytes, including trailing stored bits, and returns no count.

## Test

- `b006_test_flag_01`: wait-any returns the full pre-clear snapshot while clearing the requested matches and preserving an unrelated bit.
- `b006_test_flag_02`: wait-all with NoClear returns and retains a superset containing an unrelated bit.
- `b006_test_flag_03`: repeated zero-time NoClear wait-any demonstrates persistent level readiness.
- `b006_test_flag_04`: overlapping set adds a new bit without toggling an already-set bit.
- `b006_test_comp_01`: event flags gate a synchronous RGB-to-HSV conversion, then NoClear observes completion and full state.
- `b006_test_color_01`: HSV hue 129 enters region 3 at its zero-remainder boundary; integer division makes q=199 for v=200.
- `b006_test_color_02`: HSV hue 172 enters region 4 at its zero-remainder boundary.
- `b006_test_color_03`: red-maximum RGB conversion wraps a negative signed hue intermediate into `uint8_t`.
- `b006_test_color_04`: nonblack grayscale conversion yields zero hue and saturation with value preserved.
- `b006_test_color_05`: zero-value HSV conversion yields black despite nonzero hue and saturation.

Semaphore waits are zero-time only; there are no tasks, timing assertions, GUI side effects, or asynchronous operations. BitBuffer allocation is followed by reset before reads or writes to its parity storage. EventFlag waits use only immediately satisfied zero-time conditions. All objects are freed on the successful path. Full source fingerprints are included in each seed, including both families in same-split compositions.
