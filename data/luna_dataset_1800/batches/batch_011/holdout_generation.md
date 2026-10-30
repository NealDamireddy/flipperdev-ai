# Batch 011 holdout authoring report

Authored 12 source-grounded examples: four validation cases each for `scale_bit_lib_field_serialization` and `scale_datetime_calendar_conversion`, plus four test cases for `scale_flipper_format_memory_records`. All rows use the pinned Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, native `gpt-6-luna` / medium session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`, and GPL-3.0 provenance.

## Source and API checks

- Bit-library rows use public `bit_lib` APIs found in the pinned F7 API symbol export. Unaligned `bit_lib_get_bits_16` input includes a following padded byte as required by the implementation’s unaligned read path. Destination copy assertions cover only the copied field and untouched surrounding bits; push uses a nonempty two-byte buffer.
- DateTime rows use the pinned Gregorian leap-year/month logic and UTC timestamp conversion. They distinguish conversion range from `datetime_validate_datetime`’s explicit 2000–2099 bound. No timezone, elapsed timer, or impossible month/day validation behavior is asserted.
- FlipperFormat rows use `flipper_format_string_alloc` and public read/write/cursor/delete APIs only. They do not allocate Storage-backed instances or call file open/write APIs. `flipper_format_i.h` and stream internals are present only in the source provenance manifest, not included by candidate code.
- All candidate API symbols were found in `Momentum-Firmware/targets/f7/api_symbols.csv` at the pinned commit. Source blob IDs and SHA-256 values are embedded per row.

No SDK build or independent acceptance was performed; pipeline and independent review remain required.
