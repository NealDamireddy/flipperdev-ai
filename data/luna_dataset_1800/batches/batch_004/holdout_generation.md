# Batch 004 holdout generation report

Authored natively with gpt-6-luna, medium effort, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`. Ten API-usage scenarios were authored: five validation examples in frozen family `scale_bit_buffer`, and five test examples in frozen family `scale_color_conversion`. No compiler-repair variants were added, and no rows repeat a prior batch 001–003 scenario.

Each row has a substantive prompt and rationale, a complete standalone C entry point and `application.fam`, and pinned source provenance copied from the earlier registered family seed. All source paths, commit/blob identifiers, license, and SHA-256 values remain frozen. Buffers are initialized before reads or parity writes and freed; no tasks, waits, GUI, or timing assertions are used. Candidate answers have not been compiled or self-accepted.

## Validation scenarios

1. Resize logical size in bits and bytes at buffer capacity, checking partial-byte state.
2. Copy an exclusive left prefix into a capacity-bounded destination.
3. Copy a right suffix by byte index and verify resulting logical size.
4. Append one byte-aligned BitBuffer to another and verify concatenation.
5. Serialize two data bytes with distinct parity bits across output-byte boundaries.

## Test scenarios

1. RGB bytewise comparison for equality and one-channel difference.
2. HSV bytewise comparison for equality and saturation difference.
3. Convert sector-start green HSV to RGB and back, asserting integer hue quantization from 86 to 85.
4. Check red-first branch behavior when red and green channels tie for maximum.
5. Check low-value HSV integer truncation for non-dominant channels.

The scratch folder includes the exact authoring helper and notes on source grounding and prior-scenario exclusions.
