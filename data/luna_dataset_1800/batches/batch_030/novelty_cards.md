# Batch 030 novelty cards

Compared to the latest selected export `export_auto_f84480fa9a531747` (382 accepted rows): no candidate uses the registered SceneManager state-transition family. The nearest GUI records manipulate inputs, settings, or button callbacks, but they do not check SceneManager navigation history or lifecycle callbacks.

| Candidate | Closest comparator | New algorithm or behavior |
|---|---|---|
| dirty_back_guard | `b018_train_varitem_02` (editable settings state) | Consumed first Back clears dirty state; unconsumed next Back performs stack pop. |
| capture_draft_restore | `b008_train_byteinput_01` (persistent edit buffer) | Per-scene state retained across pushed review and popped return, then custom event advances from active capture. |
| event_route | `b018_train_buttonmenu_02` (action callback dispatch) | Top-scene-only custom event routing with code-specific consumption and a distinct completion handler. |
| recovery_priority | no close match | Ordered search through navigation history, state preservation on selected checkpoint, and false/no-change case. |
| dashboard_return | no close match | Collapse multi-step flow to dashboard-root plus a fresh destination, then verify Back returns to root. |
| cancel_stage_fallback | recovery_priority in this batch | Single-target prior-scene rollback removes optional and confirmation screens, then normal Back uses remaining history. |

These workflows share a SceneManager API, but each exercises a distinct control-flow contract: event consumption, ordinary push/pop restoration, current-scene event delivery, ordered prior-scene choice, root-retaining reset, and targeted rollback. The reviewer should judge whether `dashboard_return` is sufficiently distinct from the host probe’s contract demonstration.
