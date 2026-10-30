# Batch 050 novelty cards

Compared against current selected TRAIN export `export_auto_d8027533dcae062a` (467 accepted; manifest SHA-256 `549dfa252b5f6e585e1ca2584000b3cf2d099d935a7827441331bda18e915d28`) and pending B049 cards. B049's pending behaviors are BitLib parity/CRC validation, not these families.

| Candidate | Current accepted parent | New algorithm / product behavior | Nearest existing comparison |
|---|---|---|---|
| `b050_train_extend_varint_stream_feed` | `b034_train_extend_varint_frame_validate` | Persistent bounded frame decoder fed across arbitrary chunks; reports NeedMore/Invalid/Complete and exact consumed bytes; validates CRC before atomic output commit; reset after terminal state. | B034 validates a complete contiguous frame and rejects trailing bytes; it has no persistent partial-input state or consumed-count contract. |
| `b050_train_extend_utf8_wrapped_line_page` | `b034_train_extend_utf8_label_pagination` | Add line wrapping that prefers ASCII word spaces and honors explicit newlines, returning byte continuation offsets and codepoint-bounded lines. It explicitly does not claim grapheme or pixel-width layout. | B034 paginates by a fixed number of codepoints; it does not wrap at word boundaries or treat newlines as forced breaks. |
| `b050_train_extend_property_prefix_snapshot` | `b040_train_extend_property_upsert_table` | Emit copied property snapshots in insertion order using component-boundary prefix matching; recompute the output batch's `last` marker and verify boundary decoys/no-match behavior. | B040 stores and upserts keys and counts source batch markers; it does not filter or emit a stable prefix-selected view. |

The SimpleArray keyed insertion/deletion proposal was not selected for this bounded three-row batch. A dedicated pinned-source SimpleArray host runner exists; its availability was not a reason to exclude the idea. No extra candidate is added to fill the slot.
