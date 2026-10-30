# Batch 065 authoring report

Candidate JSONL SHA-256: `d7a07f447842d2d53734b6e7fe78005adcd97147c8e35499412cbc5ad94765d5`.

## Novelty cards

1. `b065_train_extend_csv_quoted_atomic_import` extends the accepted semicolon telemetry utility into a three-column CSV state machine. Compared with accepted B034's semicolon record parsing, it handles quoted commas and doubled quotes, rejects illegal quote placement/after-close text/overlong or extra columns, and commits all output fields only after the complete CSV row validates.
2. `b065_train_extend_percent_decode_transaction` adds bounded percent decoding to the accepted status-log app, including an explicit `%00` rejection policy and literal-plus preservation. No selected candidate covered percent-triplet decoding or embedded-NUL policy.
3. `b065_train_extend_array_stable_first_record_dedup` scans owned telemetry records in SimpleArray and returns first-occurrence indices in stable order without mutating/compacting the input. This differs from B054's insert/delete membership transaction and B034's updates of known keys.

Rejected near-duplicates: additional required-option permutations were excluded because B022 already tests order and duplicate handling; another UTF-8 wrapping/width variant was excluded because B050 covers codepoint pagination and wrapping; another string redactor/config key parser was excluded because B040 covers semicolon token-value redaction and B019 covers transactional settings commands.

## Provenance and verification

All candidates are TRAIN, preserve accepted parent files/FAM IDs and source bindings, and retain GPL-3.0 pinned metadata at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Native author metadata: gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. RawCandidateSeed validation passed 3/3.

Exact selected parent and extension C programs passed all three pinned-source pairs (6/6 compile+run). String pair report `data/luna_dataset_1800/host_oracle_trial/b065_csv_percent_pairs_r6/report.json` SHA-256 `2c0a35b64c39a824032233c7649193623c73cf848c7dfbc371db817de97d7b36`. SimpleArray pair report `data/luna_dataset_1800/host_oracle_trial/b065_array_pair_r1/report.json` SHA-256 `bfce2d02a5702f74d162e0f60c9c40f4f6fcd502e43f03ba60879e735c9c7777`; the only allocator adapter reproduces the pinned zero-fill allocation contract with `calloc`, while the SimpleArray and FuriString implementations are pinned sources. No SDK build or device behavior is claimed.
