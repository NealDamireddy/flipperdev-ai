# Batch 024 novelty cards (against current selected export, 366 accepted rows)

| Planned candidate | Nearest selected accepted example | New API behavior and user task |
|---|---|---|
| `array_01` recent sample window | `b006_train_strint_01` computes a min/max/sum summary from parsed readings | Maintain a fixed-capacity circular window with `SimpleArray` storage and derive the range/mean from the post-wrap retained samples. |
| `array_02` owned telemetry label snapshot | `b005_train_str_03` clones scratch tokens into `StrBuffer` | Deep-copy a fixed indexed array of records that own FuriStrings, then mutate the live table while the snapshot retains old labels and values; exercise SimpleArray init/copy/reset callbacks. |
| `array_03` reusable packet workspace | `b005_train_var_02` walks encoded values in a stream | Reuse fixed byte storage across two different packet lengths with explicit reset/re-init and parse complete headers/payloads; this is a workspace lifecycle task, not a varint cursor walk. |
| `array_04` sorted threshold calibration table | `b006_train_path_03` constructs a sibling path and components | Sort a fixed set of measurement thresholds in place, then classify a new sample by lower-bound search in the calibrated bands. |
| `string_01` UTF-8 safe display label truncation | `b001_train_str_03` checks case-insensitive filename suffixes | Use the exported UTF-8 state decoder to cut at a complete codepoint boundary, append the Unicode ellipsis, and reject incomplete input without changing the output. |

The selected registry had no accepted `scale_simple_array` examples. I confirmed the pinned firmware allocator clears allocations (`furi/core/memmgr.c` delegates to `pvPortMalloc`; the pinned heap implementation zeroes the returned region), which is required by `simple_array_alloc` before its first reset/init. No code relies on zero-filled element contents: every initialized element/value is written before reading. `simple_array_is_equal` is intentionally avoided. The distinct candidates focus on owned callbacks, fixed storage lifecycle, and a practical sample window rather than varying constants.
