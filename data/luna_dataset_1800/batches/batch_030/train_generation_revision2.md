# Batch 030 revision 2

This revision preserves all six IDs and all source bindings. Only `b030_train_scene_event_route` changed. Its prompt now distinguishes a custom event left unconsumed by the active handler from SceneManager's Back fallback: unknown event 73 leaves selection active, while Back is unconsumed by that scene and falls through to home. The app reopens selection, routes event 72 to completion, and checks a separate completion-only event.

All six rows passed a fresh actual pinned-source SceneManager host run.
