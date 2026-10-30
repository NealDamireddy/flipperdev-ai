# Batch 019 candidate revision 3

Revision 3 is based on the frozen `revision2/candidates.jsonl`. It preserves all three IDs and changes only the settings transaction and journal rows; the accepted export-name allocator row is object-identical to revision 2.

- **Settings transaction:** The prompt now requires a concrete public `ConfigBatchReport` and `b019_train_config_transaction_01_run(ConfigBatchReport*)` result interface. The report exposes the actual snapshots, canonical strings, commit booleans, and parser statuses after each batch. The entry point calls the interface and checks the zero-based oracle `[11, 31, -3]` / `0=11;1=31;2=-3`, including unchanged state and `StrintParseOverflowError` after the rejected batch. The pinned F7 SDK marks standard `printf` unavailable (`-`); although `__wrap_printf` and its wrapper header are exported, this revision uses the documented result interface and adds no printing dependency.
- **Journal parser:** Prompt, explanation, and scenario now consistently specify unknown-frame CRC `0x36D71EBE`, little-endian bytes `BE 1E D7 36`. The exact C answer is unchanged from revision 2 because it already uses those bytes and passes the independent fixture oracle.
- **Export allocator:** Unchanged from revision 2.

## Host execution

Ran all three exact revision3 candidates through the actual pure-memory host CLI in a fresh output directory:

```text
python3 data/luna_dataset_1800/host_oracle_trial/run_memory_candidates.py \
  --candidates data/luna_dataset_1800/batches/batch_019/train_candidates_revision3.jsonl \
  --output data/luna_dataset_1800/host_oracle_trial/batch_019_train_revision3_final
```

All three passed; there were no runtime failures, timeouts, compile failures, or unsupported candidates. No SDK build or hardware run was performed. The host run invokes the entry point, which calls the public settings-report function and asserts its returned fields; no stdout output is expected.

- Candidate JSONL SHA-256: `27aefab149051d791dc26190a89595a977984242cc5e28320ab6f8417434088a`
- Host report SHA-256: `62017275b316aeb774609cb5722af54ccfdba5ff369285a50881b52b83592c18`
