# Batch 015 holdout revision 3

This revision is based on `holdout_candidates_revision2.jsonl` and preserves the same ten candidate IDs. Only `b015_val_bit_04` and `b015_val_bit_08` differ from revision 2; the other eight rows are unchanged.

- **bit04 restored to the original candidate.** The pinned implementation uses source offset 1 and destination base 2. The six source bits are `0x2B`; with groups of three payload bits and one marker, the first marker lands at destination index 5. Thus the original `0x56` payload, bit-5 corruption, and decoded `0x2B` are correct. The host arbitration report confirms the exact original candidate passes and revision 2 fails. Revision 3 restores the complete original candidate row, including provenance.
- **bit08 uses `bit_lib_get_bits_16` for the ten-bit reversed slice.** The public header declares `bit_lib_get_bits` as returning `uint8_t`; it cannot express a ten-bit result. The public `bit_lib_get_bits_16` returns `uint16_t`, and its implementation handles fields up to 16 bits. The pinned F7 SDK marks it exported. The expected reversed value remains `0x38D`; the prior host report failed at the comparison using the eight-bit getter. Source paths, pinned commit, blob IDs, SHA-256 bindings, split, family, and author provenance are preserved.

No host runner or SDK build was run for this revision. The provided host reports were read as evidence only.
