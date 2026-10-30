# Batch 049 novelty cards

| Candidate | Closest prior accepted BitLib examples | New behavior |
| --- | --- | --- |
| `b049_val_bitlib_crc8_atomic_01` | B039 telemetry parser and B015 parity-framed packet | CRC-8/SMBus check-vector validation controls atomic publication; rejects a bad trailer without altering prior output. |
| `b049_val_bitlib_crc16_wire_01` | B039 telemetry parser; B015 unaligned subfield reversal | Reflected CRC-16/ARC check, little-endian trailer interpretation, whole-word bit-reversal field normalization, then staged parse. |
| `b049_val_bitlib_parity32_snapshot_01` | B015 parity frame and B043 parity metadata slice | Calls the distinct `bit_lib_test_parity_32` API on four uint32 words, checks both parity polarities, and commits only a wholly valid snapshot. |

Published check-vector references: CRC-8/SMBus (`poly=07`, init 00, non-reflected, xor 00, check F4) and CRC-16/ARC (`poly=8005`, init 0000, reflected input/output, xor 0000, check BB3D) from the [CRC RevEng catalogue](https://reveng.sourceforge.io/crc-catalogue/1-15.htm) and [16-bit catalogue](https://reveng.sourceforge.io/crc-catalogue/16.htm). The fixed packet CRC-16/ARC value 0x81D1 was independently derived with the reflected 0xA001 recurrence over bytes 6C 21 D2 A5; the 16-bit word D2A5 reverses to A54B by direct bit-position mapping. Parity bit expectations derive from independently counted popcounts.
