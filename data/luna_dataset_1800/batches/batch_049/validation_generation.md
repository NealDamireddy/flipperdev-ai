# Batch 049 generation report

Three validation candidates use only the registered `scale_bit_lib_field_serialization` family and pinned BitLib header/implementation. They cover CRC-8/SMBus transactional admission, a reflected CRC-16/ARC frame with little-endian checksum and bit-reversed data field, and atomic 32-bit parity snapshot validation. Fixed CRC check vectors are published in the CRC RevEng catalogue; packet CRC and parity values were independently derived.

The family’s split remains validation. No train CRC-32 API is called. Source hashes/blob IDs and GPL-3.0 provenance are embedded in each seed. No SDK build was run by the author; an actual pinned-source host run and independent reviewer verification are required before staging or acceptance.

RawCandidateSeed and pinned-source manifest verification passed 3/3. Actual pinned BitLib host compile/run passed 3/3 (report SHA-256 `553c572d87141c69e47bb098634f387ab1700b52b9035b686bc5ca3598f96f6a`). Candidate JSONL SHA-256: `4ffa0e9481e19e6103b57f06514266cf0a2504f1f422d19e9d366116593bec32`. No SDK build was run by the author; independent review pending.
