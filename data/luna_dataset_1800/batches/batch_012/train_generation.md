# Batch 012 compiler-error repair candidates

Authored 14 train repair candidates from 14 distinct accepted parents in `batch_008/revision2/run/release/train.jsonl`. The three Popup candidates and the near-duplicate `b008_train_byteinput_03` were not used. Every answer is copied exactly from its accepted parent release row. Every broken input contains both the parent `application.fam` and the complete parent C file, with one targeted source-contract mismatch.

| Parent behavior | Broken contract introduced |
|---|---|
| `b008_train_submenu_01` | Standard submenu callback has an extra unsupported parameter |
| `b008_train_submenu_02` | Lockable submenu call swaps callback context and locked boolean |
| `b008_train_varitem_01` | Variable-item changed callback has an extra parameter |
| `b008_train_varitem_02` | Context getter receives a `VariableItemList*` instead of `VariableItem*` |
| `b008_train_varitem_03` | Lock boolean and `const char*` explanation arguments are swapped |
| `b008_train_textinput_01` | TextInput result callback has an unsupported length parameter |
| `b008_train_textinput_02` | Validator is declared `void` instead of returning the required `bool` |
| `b008_train_textinput_03` | Result buffer pointer and byte capacity arguments are reversed |
| `b008_train_byteinput_01` | Changed callback parameter type does not match `ByteChangedCallback(void*)` |
| `b008_train_byteinput_02` | ByteInput writable storage is declared `char[]` instead of `uint8_t[]` |
| `b008_train_buttonmenu_01` | Selected callback ID setter receives a pointer instead of `uint32_t` ID |
| `b008_train_buttonmenu_02` | ButtonMenu item ID and callback arguments are reversed |
| `b008_train_widget_01` | Widget button callback parameters are in the wrong order |
| `b008_train_widget_03` | `WidgetElement*` text-box result is assigned to `Widget*` |

## Provenance and review status

Rows retain the accepted parent family, pinned source paths and hashes, commit, GPL-3.0 license, and pin metadata. Candidate IDs follow `b012_train_repair_<parent_candidate_id>`. They are bucket A `compiler_error_repair` rows assigned to train and carry native Luna authoring provenance (`gpt-6-luna`, medium, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`). Top-level parent lineage and a specific transformation description are included for each row.

Author preflight passed for 14 unique IDs/parents: all parents have `accepted: true` in the selected release; corrected answer files exactly equal those parent rows; initial broken files contain both complete build files; splits/families and hashes are preserved; and both broken and corrected C text pass a lightweight delimiter/string structural scan. No firmware files were changed. No SDK compilation was run; independent review must verify that each broken app fails the pinned compiler and its exact parent answer compiles.
