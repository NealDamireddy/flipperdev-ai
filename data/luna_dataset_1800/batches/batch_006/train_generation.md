# Batch 006 training candidates

Created 21 train candidates in eight families, using only frozen train-family sources and source paths already used in train examples. I stopped at 21 rather than stretch the remaining APIs into cosmetic variants or narrowly repeated state checks.

| Family | Count | Behavior coverage |
|---|---:|---|
| `scale_argument_parsing` | 3 | Quoted output path plus transactional CSV aggregation; valid but unsupported command dispatch; exact field-count payload parsing |
| `scale_string_integer` | 3 | Extrema/mean aggregation; strict `sequence:value` grammar; numeric uniqueness across base-zero radix aliases |
| `scale_path_helpers` | 3 | Derive a sibling artifact from a nested file; file-versus-directory classification; append components then derive indexing keys |
| `scale_message_queue` | 3 | FIFO sequence verification during aggregation; staged batch rollback on capacity overflow; per-channel totals while draining |
| `scale_hex_conversion` | 3 | Separate type/payload/trailer parsing; mixed endian field extraction; later-field failure while retaining earlier decoded value |
| `scale_varint_encoding` | 3 | Count-prefixed signed record decode; adjacent length-prefixed frames; defer incomplete final value without cursor advance |
| `v2_furi_string_builder` | 3 | Delimited row to canonical report; copy-before-edit source preservation; ordered multi-line diagnostic formatting |
| `train_family_furi_mutex_synchronization` | 0 | Omitted because the useful single-threaded ownership/depth cases are already represented; no concurrency behavior was invented without an execution-capable example |

## Provenance and review status

Every row is assigned to its registry train family, includes the complete external app manifest and C source, and carries pinned Momentum source paths, source hashes, `GPL-3.0`, and native Luna authoring provenance (`gpt-6-luna`, medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`). No firmware files were changed. The source manifest/hash preflight and include/schema checks passed for all 21 unique IDs. No SDK build or runtime execution was performed; independent review remains necessary.

The diversity audit’s CRC warning was followed: batch006 adds no CRC examples. SimpleArray also remains unused because safe lifecycle/initialization behavior is not a useful unverified assumption. Validation/test-only families were not touched. These are additional candidate tasks, not claims of device execution.

## Revision 2 author correction

`train_candidates_revision2.jsonl` preserves the original 21 candidate IDs and changes only `b006_train_args_03`. It now parses the declared byte count, checks that the token contains exactly twice that many hex characters before calling the decoder, and proves the undersized-token branch skips decoding. The helper’s preflight now requires this guard for declared-width hex decoding. No SDK build was run.
