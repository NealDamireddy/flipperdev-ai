# Batch 015 holdout authoring report

Authored 10 validation candidates: eight for `scale_bit_lib_field_serialization` and two for `scale_datetime_calendar_conversion`. Coverage includes cross-byte field edits, padded 32-bit frame extraction, fast in-byte bit-order normalization, fixed marker parity encode/check/remove, unaligned bit de-stuffing, packed BCD validity, numeric status-mask/popcount behavior, unaligned slice reversal, component-only DateTime validation behavior, and a UTC weekly schedule crossing a month boundary.

## Provenance and API scope

- Every candidate targets only its registered bit_lib or DateTime source paths at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, and records per-file Git blob IDs, SHA-256 values, and GPL-3.0 provenance.
- Repository license evidence is `LICENSE` blob `f288702d2fa16d3cdf0035b15a9fcbc552cd88e7`, SHA-256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`. F7 API symbol oracle is pinned `targets/f7/api_symbols.csv`, blob `3ed0bea12e122edc4359ab4a72f6f838e1bfb101`, SHA-256 `a2bdb9893ba57ac6ccc4eae2e66ab201fa84f48508347f4c52685cfb3c3a8d4f`.
- All called functions were checked against the pinned F7 export. Header macros used for numeric status bits are in the exported bit_lib header. No unexported math functions, CRC targets, debug printing, unsafe aliasing, overlapping copy, or zero-length/zero-period operations are used.
- Every unaligned read has accessible padding. The `bit_lib_add_parity` case uses exact groups and only fixed Always0 parity semantics; the BCD invalid case trusts `is_bcd` and does not assert its accumulator.
- The DateTime February 30 case deliberately demonstrates the component-only validator boundary and arithmetic conversion behavior. The weekly schedule derives eight consecutive UTC entries from one anchor and checks Monday-based weekday rollover and the January-to-February transition.

## Prior-case comparison

Reviewed full prompts and C answers from batch 011 revision 2 and its accepted export, plus prior bit_buffer validation candidates. These rows do not repeat the prior endian roundtrip, unaligned 16-bit extraction, non-overlap copy, or push-window case; nor the prior leap-century/month-length, leap-day timestamp roundtrip, or 2099/2100 one-second boundary. They also do not reuse BitBuffer partial-byte, parity metadata, byte-slice, or copy cases. Batch 013 has no candidate rows for these families.

No SDK build or runtime test was performed. The pipeline and independent reviewer must evaluate these candidates.
