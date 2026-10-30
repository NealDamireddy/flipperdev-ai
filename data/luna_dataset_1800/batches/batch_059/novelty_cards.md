# Batch 059 novelty cards

## b059_val_nfc_3a_uid_shape_01
- Closest family behavior: prior reviewed NFC scope notes only; no selected-export collision.
- New behavior: a stateful length-validation sequence covering 4/7/10-byte acceptance and rejected-update preservation of the last successful 7-byte UID.
- Why distinct: verifies mutation atomicity across multiple accepted sizes instead of a single setter smoke test.

## b059_val_nfc_3a_cuid_sak_01
- Closest family behavior: b059_val_nfc_3a_uid_shape_01.
- New behavior: independent 7-byte CUID derivation, ATQA copy semantics, and SAK bit-5 capability classification.
- Why distinct: metadata derivation and capability-bit interpretation, not UID-length acceptance or invalid-write preservation.

## b059_val_nfc_15693_uid_canonical_01
- Closest family behavior: b059_val_nfc_3a_uid_shape_01.
- New behavior: protocol-specific 8-byte UID canonicalization to E0 prefix and manufacturer-byte extraction, with invalid-length state preservation.
- Why distinct: tests ISO15693 canonical representation and identifier metadata rather than the 3A UID shape contract.
