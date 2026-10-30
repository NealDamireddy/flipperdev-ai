# Batch 005 training candidates

Authored 28 train candidates across seven assigned families. I stopped at 28 because the remaining source combinations were trending toward reworded parser demonstrations, numeric substitutions, or assertions without an independent oracle. No SDK build was run; serialized compilation and acceptance remain the independent reviewer's work.

| Family | Count | Distinct scenario coverage |
|---|---:|---|
| `scale_argument_parsing` | 5 | Quoted path plus duration, command/hex/varint framing, reject unconsumed option, first invalid nibble offset, bounded value before varint encoding |
| `scale_string_integer` | 4 | Signed aggregate, mixed radix aggregate, overflow with no partial publication, signed delimited values encoded/decoded in a stream |
| `scale_varint_encoding` | 4 | Hex payload length-prefix and CRC chaining, cursor over variable-width unsigned values, mixed signed/unsigned checksummed frame, defer incomplete continuation byte |
| `scale_message_queue` | 4 | Parsed typed event commit/consume, bounded FIFO overflow, parse overflow before queue commit, rollback of partially staged batch |
| `scale_path_helpers` | 4 | Hierarchical decomposition, extension/name filtering, quoted relative path canonicalization, dotted directory versus leaf extension |
| `v2_furi_string_builder` | 4 | Owned status-log snapshots with CRC, delimited fields summarized, clone lifetime across source reset, byte-length checksum |
| `scale_hex_conversion` | 3 | Lowercase payload canonicalized, command payload checked against independent CRC literal, invalid nibble mapped to byte/half-byte |

## Provenance and limits

Each row points to pinned `Momentum-Firmware` source files and source manifest hashes, uses the registry's train family, carries `GPL-3.0`, and records native Luna authoring (`gpt-6-luna`, medium effort, `native_agent_authored`) with session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. The assigned source code was read-only. `lib/toolbox/str_buffer.{h,c}` is included only as the explicitly authorized same-split companion for the FuriString utility scenarios. The family-specific source lists plus companion paths are recorded per seed.

These are source-grounded teaching candidates, not accepted examples. In particular SDK compilation, resource diagnostics, and exact behavioral verification are pending external review. CRC scenarios use the known CRC-32 value for bytes `01 02 03` (`0x55BC801D`) or a chunk-versus-whole invariant; no weak same-call equality or seed-inequality-only assertion is intentionally included.

## Revision 2 author corrections

`train_candidates_revision2.jsonl` preserves all 28 original candidate IDs and changes only the six rows independently identified as repairable: `args_01`, `args_03`, and `path_03` now escape embedded quotes in their C literals; `hex_02` binds the `args.h`/`args.c` API it calls; `str_03` binds `str_buffer.h`/`str_buffer.c`; and `strint_04` asserts the correct three-byte encoded length for `-17` plus `300`. The other rejected rows are copied unchanged for lineage. No compilation was run. The author helper now preserves C quote escapes and has a preflight that rejects malformed nested quotes; its positive and negative cases and generated quote literals were checked.
