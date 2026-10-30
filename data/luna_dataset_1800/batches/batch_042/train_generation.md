# Batch 042 feature-extension pilot

Four accepted SceneManager applications were extended with new state and recovery paths. Each task includes complete original parent FAM/C files in the prompt and `base_files`, preserves app identity and source bindings, and records parent lineage. Current selected export at final preflight is `export_auto_5b08b7ffb02b8490` (443 accepted; manifest SHA `8be156835dc4c7bd4654c12926703fb22f966c865bd5f3b36affc3b26d649da9`). All four parent rows remain present and byte-for-byte identical in the selected export.

| Candidate | Parent | Added behavior |
|---|---|---|
| `b042_train_extend_scene_capture_validation_retry` | `b030_train_scene_capture_draft_restore` | The added review event handler is separate from the existing submit event. It stores the rejected field marker, searches to the previous capture scene, and leaves the scene state intact. The second cycle proves the validation-rejection route does not reach receipt or erase the partial record. |
| `b042_train_extend_scene_dashboard_fresh_scan_state` | `b030_train_scene_dashboard_return` | Each entry callback for the scan scene resets only its own scene state. The extension seeds stale data before the first fresh scan and before the second cycle, then checks the new scan starts at zero, dashboard state remains 19, and the original root-only Back destination is retained. |
| `b042_train_extend_scene_settings_explicit_save` | `b030_train_scene_dirty_back_guard` | The event handler consumes Save only from the dirty editor, copies the draft into a committed slot, clears dirty state, and enters Summary. The new assertions verify saved value 9 survives a later discarded draft value 10, while all original dirty-Back checks still pass. |
| `b042_train_extend_scene_recovery_missing_primary_fallback` | `b030_train_scene_recovery_priority` | A second independent SceneManager starts a flow without the preferred Source checkpoint. The existing ordered `search_and_switch_to_previous_scene_one_of` must skip absent Source and select Dashboard; exact state and callback counts distinguish fallback from a failed search or accidental Source entry. |

## Verification

The actual pinned SceneManager host runner passed all four unchanged parents and all four extensions. The report is `data/luna_dataset_1800/host_oracle_trial/batch042_scene_pairs/report.json` (SHA-256 `c04f75b32a31d44ef82ffd9744448c2247990406be52659813944fc425be9c5b`). It executes the actual pinned SceneManager implementation; no GUI or hardware behavior was mocked. No firmware SDK build was run by the author, and no device runtime claim is made. Independent reviewer owns fresh SDK checks.

Pinned source hashes for `applications/services/gui/scene_manager.c` and `.h` matched the corpus manifest and local checkout. The generator identity is the actual native Luna session in `ready.json`; no external model API was used.
