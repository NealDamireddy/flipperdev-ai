# Batch 043 novelty cards

- `b043_val_bitbuffer_01` — nearest: `b039_val_bitbuffer_01` (whole nine-byte parity decode/encode) and `b006_val_bit_02` (copy preserves destination parity). New behavior: extract indices 7–8 straddling the metadata byte boundary, normalize their parity positions into a new two-byte segment, and serialize the 18-bit slice against an independent fixed fixture.
- `b043_val_datetime_01` — nearest: `b041_val_datetime_01` (strict next-weekday overflow check) and `b015_val_datetime_02` (fixed-count daily schedule). New behavior: end-inclusive timestamp range enumeration at the exact uint32 maximum, stop before post-end addition, and reject a non-day-aligned endpoint transactionally.
