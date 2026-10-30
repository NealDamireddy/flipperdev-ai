# Batch 057 generation report

One TEST candidate was authored for the registered `scale_offline_infrared_encoder_decoder` family. The task uses only the public `infrared.h` decoder API with synthetic timing data. The app copies each borrowed `InfraredMessage` before the next decoder operation and stores at most two owned press records. A standard NEC repeat is coalesced only when protocol, address, and command match the current press; a new non-repeat command flushes the previous record.

The expected trace is independently fixed from standard NEC framing: address bytes `0x10, 0xEF`, command bytes `0x5A, 0xA5`, one repeat header after an in-range 110 ms gap, then address `0x10` with command bytes `0x24, 0xDB`. The host app was compiled and run against the complete pinned infrared implementation set. It exited successfully. This is offline host evidence only; no radio or device operation was performed. The independent SDK and source/liveness gates remain with the reviewer.

All registered source paths are bound to Momentum-Firmware revision `d3f89dfe2ef6b01839201598e9be1590cba80322` with SHA-256 and Git blob provenance in the seed. License metadata is GPL-3.0. `RawCandidateSeed` validation used the repository virtual environment.

Generator metadata: `gpt-6-luna`, medium effort, native agent-authored, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`.
