# Batch 041 novelty cards

- `b041_val_bitbuffer_01` — nearest: `b002_val_bitbuffer_01` (append individual bits) and `b004_val_bitbuffer_04` (append byte-aligned buffers). New API boundary: append a byte array after an existing three-bit prefix. Verifies next-rounded-byte storage placement, logical bit count, zero padding from reset, and the previously uncovered append_bytes operation.
- `b041_val_bitlib_01` — nearest: `b015_val_bit_02` (packed field reads). New behavior: a nonzero-start round-robin collector uses the BitLib increment/wrap macro to traverse four fixed 5-bit channel slots while storing by slot identity; expected traversal wraps 3→0 without treating trailing padding as another field.
- `b041_val_datetime_01` — nearest: `b039_val_datetime_01` (weekday-filtered schedule). New behavior: strict next occurrence for one requested weekday, retaining UTC time and month-boundary date, with explicit uint32 overflow preflight and unchanged output on failure.
