# Batch 030 native TRAIN candidates

Authored six original SceneManager workflows after comparing the current selected TRAIN export. The selected export contained no rows using `gui_scene_manager_state_transitions`; nearby GUI examples target widget configuration, text input, or button actions rather than navigation-stack state and transitions. These candidates focus on distinct stack behavior and event-consumption contracts.

| Candidate | New behavior | Closest existing work and difference |
|---|---|---|
| `b030_train_scene_dirty_back_guard` | First Back consumes a dirty edit; second Back leaves editor; draft state survives. | GUI callback workflows such as `b018_train_varitem_02` retain editable values; this adds SceneManager Back consumption and stack fallthrough. |
| `b030_train_scene_capture_draft_restore` | Return from review to a partially completed capture scene, then submit to receipt. | Similar form state retention exists in GUI settings tasks; this verifies persistent SceneManager per-scene state across a pushed review scene. |
| `b030_train_scene_event_route` | Only event 72 on the active selection scene advances; a different event is ignored, and the completion scene handles its own event. | Button menu candidates dispatch user choices via callbacks; this exercises SceneManager's current-scene custom-event routing and consumption result. |
| `b030_train_scene_recovery_priority` | On transfer recovery, caller-supplied checkpoint priority selects source selection and preserves its state; absent checkpoint leaves scene unchanged. | No close accepted SceneManager example exists; nearest GUI setting flows preserve state but do not use ordered previous-stack selection. |
| `b030_train_scene_dashboard_return` | Close a multi-step maintenance history to a fresh scan while retaining dashboard as Back destination. | The host probe covers the underlying retain-root contract; this candidate makes it a maintenance workflow with state and Back assertions. |
| `b030_train_scene_cancel_stage_fallback` | Skip optional avatar setup back to credentials, then verify Back reaches welcome with the form state intact. | Recovery priority above uses one-of ordered matching; this uses single-target prior-scene search followed by ordinary Back. |

All six rows bind only the registered pinned SceneManager header and implementation (`d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0). Handler arrays, handlers, and context have static or entry-scope lifetimes that outlast manager use. State IDs are initialized before state reads.

Actual pinned-source host runner: all six passed in `host_oracle_trial/b030_scene_manager_r4/report.json`. The host run validates these deterministic SceneManager traces against the pinned implementation and Mlib container. It does not exercise a device display or hardware. No SDK build was run.
