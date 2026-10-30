# Batch 076 author report

One TEST example was authored in the registered `scale_offline_infrared_encoder_decoder` family. The relevant public API, common decoder and SIRC source bindings are pinned to Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0; the candidate contains exact source SHA-256 and Git blob IDs.

The app constructs two synthetic 20-bit SIRC timing records from a fixed independently specified waveform. They share command `0x2A` and low address bits `0x234`; addresses `0x0234` and `0x1234` differ at address bit 12. It reuses one public decoder, waits for each frame-ending idle, and copies each handler-owned message before the next decode call. The candidate compiled and ran against every actual pinned `lib/infrared/encoder_decoder/*.c` implementation; no encoder or decoder routine was mocked and the expected message fields were derived from the independent fixed raw words. Evidence and exact commands are in `data/luna_dataset_1800/host_oracle_trial/batch076_infrared/run1/report.json`. No device, capture, or transmission claim is made.

The seed passed `RawCandidateSeed.model_validate` using repository `.venv/bin/python`. No new family was introduced.
