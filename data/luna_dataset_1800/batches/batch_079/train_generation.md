# Batch 079 authoring report

Candidate JSONL SHA-256: `c6162ce43c2b3dde9cc287c12b38e0867c2d6af031a3153231b918eee01070fe`. One complete TRAIN app was authored.

## Novelty card

- `b079_train_submenu_catalog_query_filter` takes a bounded 1–8 character text query, filters a fixed catalog using case-insensitive ASCII substring matching, rebuilds a Submenu in original catalog order, and preserves each selection through a stable catalog ID. Selecting the no-match row resets/rebinds TextInput for another query. The nearest selected Submenu matches are B010’s two-stage import chooser and profile-specific operation menu; both rebuild a second menu from a discrete choice, but neither filters a title catalog from user-entered text, preserves IDs after compaction, or supports a no-match retry path.

## Provenance and verification

RawCandidateSeed validation passed 1/1 and the candidate ID is not in the selected export. Metadata merges exact pinned GUI and TextInput source bindings from accepted TRAIN parents `b010_train_submenu_03` and `b010_train_textinput_01`; all paths are already present in selected TRAIN source bindings, pinned at `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. TextInput and Submenu callbacks only update caller-owned state and signal the app thread; the app detaches before resetting/rebuilding, uses static title storage, and frees each module only after detachment.

The pure filtering helpers and catalog were extracted unchanged from the candidate `main.c`, compiled with `cc -std=c11 -Wall -Wextra -Werror`, and passed 8 checks for mixed-case matches, stable order/IDs, no results, undersized-buffer atomicity, empty input rejection, and ID membership. Host model source: `data/luna_dataset_1800/host_oracle_trial/b079_filter_model/filter_model.c` SHA-256 `36d68a8e2fbdc4e6d188a2ba237810b0e70f951d64ca20881e8fb055c195c695`; report SHA-256 `62180b6ef26e3e3075df1df57a41738e3e8a99739b38b0fe795aeeacf184ad11`. This covers only pure filter logic; no GUI or device runtime behavior is claimed. No firmware SDK build was run by author; independent reviewer owns fresh SDK/source review.

Native author metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. Selection snapshot at authoring: export `export_auto_22999205530886de`, accepted `533`.
