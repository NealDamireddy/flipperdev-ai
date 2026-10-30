# Batch 002 source review scratch

Pinned tree: Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`.

## BitBuffer observations

- Appended bits occupy positions from least significant to most significant within each byte.
- `bit_buffer_get_size_bytes` rounds partial-byte storage upward. A partial copy stores the rounded byte while preserving exact size in bits.
- `bit_buffer_get_byte_from_bit` combines adjacent bytes; examples only read an initialized pair within allocated capacity.
- `bit_buffer_write_bytes_mid` indexes by bytes and requires the requested slice to stay inside logical size.
- Parity serialization inserts the stored parity bit after each full data byte; a one-byte test requires a two-byte output buffer and reports nine bits.
- `bit_buffer_set_byte_with_parity` requires a full logical byte, so the example appends a byte first.

## Color observations

- HSV channels are 8-bit fields; hue uses six integer regions of width 43 and integer intermediates.
- `hsv2rgb` returns value as each RGB channel for zero saturation. Hue 43 maps exactly to region 1's start. Hue 255 enters the final default region and with full saturation/value produces blue channel 15 due to integer arithmetic.
- `rgb2hsv` returns {0,0,0} before dividing when max RGB is zero. Saturation truncates `255*(max-min)/max`. Selected green and blue dominant examples have exact expected integer values.

No firmware sources were modified. Hash provenance is derived from the frozen commit and SHA-256 of the pinned working-tree source files.
