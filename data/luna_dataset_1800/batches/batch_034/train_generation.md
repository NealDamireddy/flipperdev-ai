# Batch 034 feature-extension pilot

Four complete editing tasks extend accepted TRAIN parents from the current selected export `export_auto_762c0e59dadf14b0` (manifest SHA `c2ad9f24e305f40a53d567b459b429a38de3254f3572b95c293e759f423c11d3`). Each prompt includes the complete accepted `application.fam` and C file; each row records the parent ID and full `base_files` mapping. The extension keeps the parent app ID, entry point, family, split, and source paths. `initial_broken_files` is empty because every parent is a valid accepted program.

| Candidate | Accepted parent | Added capability and preservation oracle |
|---|---|---|
| `b034_train_extend_strint_record_offsets` | `b005_train_str_02` | Adds bounded atomic record parsing with structured byte offsets; retains the original `TEMP=42/OK` summary and checks unchanged record state for six parse-error categories. |
| `b034_train_extend_array_batch_atomic` | `b024_train_array_02` | Adds duplicate-safe two-record bulk replacement; duplicate/unknown batches leave all live values unchanged, valid batch commits both together, and original deep snapshot stays unchanged. |
| `b034_train_extend_varint_frame_validate` | `b005_train_var_01` | Adds a 130-byte two-byte-varint frame decoder with length, capacity, CRC, and exact-size checks; preserves parent A1B2C3 and known CRC checks; six malformed-frame cases preserve prior output. |
| `b034_train_extend_utf8_label_pagination` | `b024_train_string_01` | Adds three-codepoint pages with byte continuation offsets; preserves six-codepoint truncation and incomplete-sequence behavior; page concatenation reconstructs `Alárm-49`, while an offset inside `á` leaves outputs unchanged. |

Host evidence runs each exact accepted parent beside its extension. The `scale_simple_array` pair uses the actual pinned `simple_array.c` and `furi/core/string.c`; the host-only allocation wrapper models the pinned allocator's zero-fill contract from `pvPortMalloc`. Other pairs use the shared host runner and actual pinned implementations. All eight paired runs passed. These are deterministic host results, not SDK/device results. No SDK build was run.

Parent accepted answer hashes:

- `b005_train_str_02`: `0d1189bc8aaa1d3ef40aface55303e8400a4ab908e603ab378095aec269b26c9`
- `b024_train_array_02`: `3f6d6f2b60814cd3af4f0a7e4bf4dd126b93682fd2400dc499de1da2c97ec701`
- `b005_train_var_01`: `670d1d14f9150c6ae38db0c7b2d70c4968e2515bc1e97421dc420fea89f3b909`
- `b024_train_string_01`: `68135c1a1f1f73c59e6399ed13db7b19f12d017fa9bd11b989d47324659057a3`

## Revision 3 inherited padding correction

The selected parser's failure helper compared `ParsedRecord` with `memcmp`, which reads unspecified padding. The immutable file `train_candidates_revision3.jsonl` (SHA-256 `a701ca1339e82f8cf2f8353ae90ee638e2d21f65a6bfc4575821840ced29cbab`) changes only this row to compare name, reading, and status fields and revises the bytewise-preservation wording to field-for-field preservation. The other three rows are retained unchanged. The exact selected base and corrected app pass the pinned host runner; report `data/luna_dataset_1800/host_oracle_trial/b034_parser_padding_fix_r1/report.json` SHA-256 `31589ce9f509f8e958ae473049be5e24e73527df48a9bcac4fb2c0a576a8cf6a`.
