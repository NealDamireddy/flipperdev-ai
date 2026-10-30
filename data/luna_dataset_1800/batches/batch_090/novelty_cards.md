# B090 card-to-inventory audit

1. **Undoable timeline reorder/split/merge** — no exact match. Closest: `b086_train_canvas_virtual_list_stable_mutations` changes row order and count, but has no weighted segments, duration conservation, split/merge, or undo.
2. **Two-stage unit-conversion settings panel** — no exact match. Closest: `b084_train_canvas_byte_window_transactional_editor` has field validation and commit/cancel, and `b086_train_canvas_multichannel_threshold_dashboard` retains per-page numeric settings; none stages a unit pair followed by a value and publishes a fixed-point converted result.
