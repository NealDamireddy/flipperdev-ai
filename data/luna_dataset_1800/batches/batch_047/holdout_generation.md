# Batch 047 holdout generation

Three TEST-only candidates add distinct public behaviors within already registered families.

- `scale_offline_infrared_encoder_decoder`: repeat the same RC5 message through one encoder to verify the per-handler toggle transition using fixed Manchester timing arrays.
- `scale_flipper_format_memory_records`: preserve an opaque six-byte binary field through the FlipperFormat hex representation, then read the following uint32 field sequentially.
- `scale_heatshrink_compression`: verify the streamed decode API returns failure when a writer callback accepts fewer bytes than the first nonempty output chunk, without asserting rollback.

All target files are pinned Momentum-Firmware GPL-3.0 at `d3f89dfe2ef6b01839201598e9be1590cba80322`. Per-file SHA-256 and Git blob IDs are embedded in seeds. Candidate novelty was checked against accepted batch007, batch009, batch011, batch013, batch014 and batch037 coverage. No SDK build, hardware use or firmware source change was made. Independent reviewer gates are pending.

All three RawCandidateSeed objects passed project `.venv` validation; every target source path matched pinned manifest SHA-256, Git blob, commit and GPL-3.0 license. All invoked library symbols are in the pinned F7 API export list. Candidate JSONL SHA-256: `1948f2cde114f4baa893ea03d42e5232daa22fc9a38434a9f171feb8fae1104b`. No SDK build or host execution was run by the author; independent review is pending.
