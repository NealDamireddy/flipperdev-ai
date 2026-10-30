# Batch 022 novelty cards (checked against selected export `export_auto_6653b63e47f089d3`)

| Planned candidate | Closest prior row | New behavior/algorithm |
|---|---|---|
| `strint_01` IPv4 parser | `b006_train_strint_02` sequence:value grammar | Parse exactly four dotted decimal octets, enforce each <=255, and commit a packed network-order address only after full validation. |
| `strint_02` semantic version | `b006_train_strint_03` numeric duplicate IDs across radices | Parse exactly three dotted unsigned components and compare tuples numerically (`2.10.3 > 2.9.9`), so digit-width lexical order cannot misclassify. |
| `strint_03` timecode | `b006_train_strint_01` measurement summary | Parse fixed-width HH:MM:SS, apply minute/second range constraints, and convert a valid tuple to elapsed seconds atomically. |
| `args_01` order-independent option parser | `b006_train_args_02` fixed command dispatch | Accept required `--name` and `--count` options in either order, while duplicate/unknown/missing options leave caller outputs untouched. |
| `hex_01` RGB color analysis | `b006_train_hex_02` mixed endian fields | Decode RGB channels, compute channel spread and re-emit canonical uppercase hex; test a color-specific derived metric. |
| `hex_02` signed 24-bit sensor conversion | `b006_train_hex_02` endian field decode | Interpret a three-byte two's-complement signed sensor quantity and verify sign extension to -1000, including malformed-input output preservation. |
| `hex_03` MAC canonicalization | `b005_train_hex_01` payload canonicalization | Convert an exact six-byte hardware address from compact hex into a 17-character colon-separated canonical form. |
| `var_01` signed delta history | `b006_train_var_01` count-prefixed signed sample roundtrip | Decode serialized deltas cumulatively into absolute readings and derive the reconstructed range; this changes the state transition and output meaning. |

Only these eight were authored: nearby families are dense and further drafts would risk recycling previous delimiter-list, path-join, frame, or CRC workflows. No GUI, HAL, storage, or validation/test-family target is used.
