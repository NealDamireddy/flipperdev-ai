# Batch 031 compiler-repair cards

Reviewed against the current selected export `export_auto_87185e39dda0964d` and its 47 accepted compiler-repair rows. Each planned parent is accepted in the current export, has an archived failing build under its original batch, and is absent from the selected repair parents.

| Planned candidate | Original parent and archived diagnostic | Closest existing repair | Distinct correction |
|---|---|---|---|
| `b031_train_repair_b005_train_str_03` | `b005_train_str_03`; `unknown type name 'StrBuffer'` and implicit declaration of `str_buffer_make_owned_clone` | `b003_train_repair_b001_train_str_01` (FuriString operation) | Bind and include the public StrBuffer header/source required by the existing owned-clone API calls. This repairs a missing public API declaration, while preserving the accepted token-clone behavior. |
| `b031_train_repair_b005_train_hex_02` | `b005_train_hex_02`; implicit declaration of `args_read_string_and_trim` under `-Werror=implicit-function-declaration` | `b003_train_repair_b001_train_hex_01` (different hex conversion behavior) | Include the public Args API header and bind its source for the already-written argument parser calls; preserve the accepted payload and CRC workflow. This is a different SDK API declaration from the StrBuffer case. |
| `b031_train_repair_b008_train_submenu_03` | `b008_train_submenu_03`; `'submenu_action' defined but not used` under `-Werror=unused-function` | `b012_train_repair_b008_train_submenu_02` (different parent and basic submenu API) | Remove the unused standard callback and make the extended callback match `submenu_add_item_ex` semantics by recording the selected ID and input type in caller-owned context. Preserve context lifetime through detachment and the selected accepted helper's thread-flag error handling. |

All correct-answer files are copied byte-for-byte from the corresponding currently selected accepted parent. Each `initial_broken_files` map contains the parent's original complete `application.fam` and C file as archived in its original batch. The reviewer must independently reproduce fail/pass; authoring did not run an SDK build.
