# Batch 036 revision 2

This immutable correction pass preserves all six candidate IDs, scenarios, prompts, source bindings, split, and all unchanged answers. It fixes only the three compiler findings from revision 1:

- `b036_train_canvas_hex_entry`: the three character terminators now use valid single-character C `\0` literals.
- `b036_train_canvas_trace_inspector`: leftward clamping uses an explicit branch to avoid the SDK's signedness warning while retaining the same zero floor.
- `b036_train_canvas_orientation_inspector`: the formatted counter line buffer is 48 bytes, sufficient for four maximum-width 16-bit decimal counters and separators.

The six direct ViewPort workflows still initialize app state and callbacks before GUI attachment, copy input events into a bounded nonblocking queue, update state outside GUI callbacks, use a zero-timeout mutex try-lock for draw-cache refresh, and render the last stable snapshot under contention. Cleanup detaches the ViewPort before freeing it and its callback state.

The source/API and static lifecycle preflights were rerun. No host GUI runtime or SDK build was run by the author; the independent reviewer owns the fresh SDK verification.
