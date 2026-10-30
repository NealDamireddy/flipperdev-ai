# Batch 039 novelty cards

- `b039_val_bitbuffer_01` — nearest: `b006_val_bit_01` (two-byte parity input) and `b004_val_bitbuffer_05` (two-byte parity output). New behavior: nine payload bytes cross the source’s parity metadata byte boundary at index 8; validates the full 81-bit independent fixture and both decode/encode semantics.
- `b039_val_bitbuffer_02` — nearest: `b002_val_bitbuffer_04` (one unaligned byte read). New behavior: reads a full 27-bit logical record with a three-bit type and three consecutive byte fields at distinct offsets, including padded final access; validates logical size separately from backing bytes.
- `b039_val_bitlib_01` — nearest: `b015_val_bit_02` (two unaligned 29-bit values). New behavior: extracts a 40-bit value through the width-appropriate 64-bit getter, parses an adjacent schema, handles the source’s required padding byte, and rejects reserved-bit violations without committing output.
- `b039_val_bitlib_02` — nearest: `b015_val_bit_06` (single BCD validity checks). New behavior: two separately validated BCD fields form one application record; either invalid field aborts the atomic commit.
- `b039_val_bitlib_03` — nearest: `b011_val_bit_03` (one four-bit copy). New behavior: validates a source marker then assembles three noncontiguous fields into a transport record while retaining reserved nibbles and leaving output unchanged on invalid input.
- `b039_val_datetime_01` — nearest: `b015_val_datetime_02` (consecutive daily schedule). New behavior: filters a UTC date stream to emit weekdays only, spanning Friday through the next Friday across a month change.
- `b039_val_datetime_02` — nearest: `b011_val_datetime_02` (month lengths) and `b015_val_datetime_02` (daily schedule). New behavior: a monthly day-31 renewal rule clamps each due date to the real month end, including leap February and 30-day months.

All rows remain VALIDATION in the three already registered families; no split or family registration changed.
