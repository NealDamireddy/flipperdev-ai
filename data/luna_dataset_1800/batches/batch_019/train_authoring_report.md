# Batch 019 training authoring report

## Scope

Three approved train-only task cards were implemented in `train_candidates.jsonl`:

1. `b019_train_config_transaction_01` stages repeated zero-based setting assignments, commits once all tokens pass exact decimal parsing, and proves a later int32 overflow leaves the committed table and rendered string unchanged.
2. `b019_train_journal_parser_01` parses typed varint records, validates fixed independent CRC fixtures, skips a valid unknown type, and rejects a corrupted record without replacing the accepted record.
3. `b019_train_export_allocator_01` allocates a batch of unique in-memory export paths, adds suffixes before the final extension, and keeps the published list intact if a later batch contains a non-ASCII leaf.

All three have complete external `.fam` files, `int32_t entrypoint(void*)` functions, bounded inputs, source-bound seed metadata, and native Luna provenance (session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`). Target families remain train-only. No GUI, RTOS, HAL, storage, filesystem, or device behavior is used.

## Lead oracle corrections applied

- The settings table uses explicitly zero-based slots. The valid batch produces `[11, 31, -3]` and `0=11;1=31;2=-3`; the overflow batch leaves that state unchanged.
- The unknown journal frame prefix `E0 02 02 10 20` uses zlib CRC-32/ISO-HDLC `0x36D71EBE`, stored little-endian as `BE 1E D7 36`. The known frame CRC remains `0xC91186D9`; total stream offset is 31 bytes.

The independent fixture constants were kept fixed during implementation. The unknown-frame CRC was checked with Python `zlib.crc32`; the resulting app also checks all record counts, sequence, payload, corruption rejection, and cursor position.

## Pure-memory host execution

Ran the actual pinned host CLI for the final three-candidate set in one invocation, using a fresh output directory:

```text
python3 data/luna_dataset_1800/host_oracle_trial/run_memory_candidates.py \
  --candidates data/luna_dataset_1800/batches/batch_019/train_candidates.jsonl \
  --output data/luna_dataset_1800/host_oracle_trial/batch_019_train_v2
```

Result: 3 passed, 0 runtime failures, 0 timeouts, 0 compile failures, 0 unsupported. Host: macOS arm64; compiler: Apple clang 17.0.0. Input SHA-256: `d70ecc65786712856181f14837ceba335056370b775383b21852fb9105ff8ef4`. Host report SHA-256: `2f9e3dbb8ad01d989aa1fd021010c4b10f7ddc25a143794af9b002d206fb8d88`.

Per-candidate exact-answer hashes:

- config transaction: `846dceb5f19317841e22b17dea1aa40c9f701776d2ebfb546f4a7deda362972d`
- journal parser: `2f995e7ee3f3f28b08d220bc783f388ed62d3b6b6829c4c542c17d3bdfe102b4`
- export allocator: `3f38c66c67e37b9006272b34b55eb1b18ca1875542dd3d8d37e1fef89164a8c4`

The run compiled and executed the pinned pure-memory library implementations. It is not an SDK build or device run and does not replace independent source/review acceptance.
