# Batch 052 authoring report

Candidate JSONL SHA-256: `9e9ca0538611194d2b266cdeae4fda1147b6718b88bafc52a87a411638c8d0d2`.

## Scope and provenance

One TRAIN feature extension was authored. It extends accepted parent `b032_train_pretty_hex_layout` in the registered `toolbox_pretty_hex_dump` family, retaining its source bindings to pinned Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322` and GPL-3.0 attribution. The parent remains accepted in current export `export_auto_05852dbe776ff640` (478 accepted; manifest SHA-256 `2a73a895c952f7a0089ef0625a75ff4ca420ef989e913dba63ada8664e91038d`), with its base files unchanged (answer SHA-256 `79015d19a7a42070fe1c0dd2c32855168477d0cef846902958179435d7c45d6d`). The row passed `RawCandidateSeed.model_validate` and selected-parent/base-file checks.

Native generation provenance is `gpt-6-luna`, medium effort, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.

## Host verification

The exact selected parent and candidate ran against the pinned `pretty_format.c` and FuriString/MLib host support: both compiled and exited 0. The 300-byte fixture checks 19 bounded rows, absolute first/intermediate/final offsets, partial final-row rendering, existing-prefix retention, no truncation notice, and invalid-width rollback. An initial host run exposed an overly strict test oracle: printable input byte `0x7C` correctly contributes another pipe character in the ASCII column. The assertion was corrected to count row newlines (the prefix plus 19 rows), and the fresh run passed both apps.

Pair input SHA-256: `262055458442ece8d8131788aed23c7fbd85edd2b6e715038561c1a45641ad39`.
Host report: `data/luna_dataset_1800/host_oracle_trial/b052_pretty_pair_r2/report.json`, SHA-256 `37de9bd658ae6f676820aaf93f467e95bcc0599da29515a3b0adcd6c57efbeef`.

This is pinned-source host execution, not a device runtime result or F7 firmware SDK build. No SDK build was run by the author; independent review owns that gate.
