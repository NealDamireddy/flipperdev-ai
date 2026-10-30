# Batch 078 author report

One validation example was authored in registered family `scale_bit_lib_field_serialization`, with `scale_bit_buffer` used as a supporting API in the same split. Both GPL-3.0 implementation/header pairs are pinned to Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, with exact source hashes in the RawCandidateSeed.

The exact app compiled and ran against pinned `bit_lib.c` and `bit_buffer.c`; only Furi assertion/utility macros were shimmed. Independent CRC-8/ATM arithmetic over `A5 02 2C 64` gives `0x0E`; the packed 43-bit fixture uses a three-bit LSB-first preamble and reserves one lookahead byte for the unaligned BitBuffer accessor. A one-bit CRC corruption is rejected without changing the previously committed record. The complete command, oracle details, and hashes are in `data/luna_dataset_1800/host_oracle_trial/batch078_bitlib_crc_packet/run1/report.json`.

The seed passed `RawCandidateSeed.model_validate` using repository `.venv/bin/python`. No firmware SDK build or device claim is made; independent review owns SDK verification.
