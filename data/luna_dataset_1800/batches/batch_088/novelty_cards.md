# B088 card-to-inventory audit

1. **Obstacle grid with shortest-path preview** — no exact match. Closest: `b082_train_canvas_panning_waypoint_map` handles grid navigation, blocked cells, and waypoint marks; it has no BFS, path feasibility, or shortest-distance output.
2. **Calibration curve editor** — no exact match. Closest: `b036_train_canvas_range_editor` constrains a two-endpoint interval; it does not edit ordered control points or interpolate a piecewise curve.
3. **Memory bitmap rotate/flip with undo** — no exact match. Existing Canvas tasks render geometry/state, but none mutate a bitmap with a reversible transform snapshot. All three proposed cards were authored.
