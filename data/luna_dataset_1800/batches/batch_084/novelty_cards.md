# B084 card-to-inventory audit

1. **Interactive histogram bin inspection** — no exact existing match. Closest are `b036_train_canvas_trace_inspector` (fixed trace pan/zoom) and `b080_train_canvas_rolling_signal_plot` (sample-history ring). This app instead bins a fixed population, changes aggregation width, and preserves fine-resolution watch annotations.
2. **Editable bounded byte window** — no exact existing match. Closest is `b036_train_canvas_hex_entry` and its `b046_train_extend_canvas_rgba_entry` extension, both sequential ASCII-string entry/parsing. This app edits arbitrary nibbles in a fixed record, pans a byte window, and gates atomic record publication on field invariants.
3. **Bounded range-select plot statistics** — skipped as an exact functional duplicate of `b046_train_extend_canvas_trace_range_stats`: both select two plot indices and report inclusive min/max/integer mean independent of endpoint order, with Back clearing the pair. No new row was made for this card.
