# Batch 034 novelty cards

Compared against current selected TRAIN export `export_auto_762c0e59dadf14b0` (395 accepted rows) and all existing candidate batches, no `feature_extension` tasks are present. The extensions retain full accepted parent files and add new observable behavior.

| Candidate | Closest comparator | New algorithm / product behavior |
|---|---|---|
| `b034_train_extend_strint_record_offsets` | Parent `b005_train_str_02` (three-field telemetry split and summary) | Structured first-error byte offsets and all-or-nothing publication, with negative cases for every separator/field class. |
| `b034_train_extend_array_batch_atomic` | Parent `b024_train_array_02` (owned snapshot of two telemetry records) | Preflight duplicate and unknown keys before mutating either live record; checks both failure atomicity and successful two-value commit. |
| `b034_train_extend_varint_frame_validate` | Parent `b005_train_var_01` (one-byte length and CRC over a fixed payload) | Bounded two-byte varint length decode for a variable-size payload, canonical prefix, capacity, exact frame size, CRC validation, and rollback on malformed input. |
| `b034_train_extend_utf8_label_pagination` | Parent `b024_train_string_01` (truncate a label to six codepoints) | Full label paging by UTF-8 byte continuation offset, three codepoints per page, boundary rejection, and lossless reconstruction. |

The four extensions use distinct parent families and new requirements. No output is based on the same answer with only labels/constants changed.
