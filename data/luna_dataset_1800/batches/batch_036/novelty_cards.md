# Batch 036 novelty cards

Compared with selected export `export_auto_40a535b565f3e3a5` (413 accepted rows), the new family has no accepted rows yet. Pending batch 033 targets the NumberInput bounded-commit view; batch 035 targets stacked Views and input composition. Neither owns the direct Canvas/ViewPort drawing and input behavior below.

| Candidate | Closest existing or pending behavior | Distinct direct interaction |
|---|---|---|
| `b036_train_canvas_grid_checklist` | NumberInput value entry | Spatial 4x3 cell cursor with edge clamping and independent persistent check bits. |
| `b036_train_canvas_scroll_sections` | View stack/list composition | Ten-item list whose selection forces a scrolling visible window and independent bookmarks. |
| `b036_train_canvas_range_editor` | NumberInput range edit | Two coupled endpoints with five-point gap, staged pair commit, and pair rollback. |
| `b036_train_canvas_trace_inspector` | data-processing apps | Interactive graph viewport with deterministic in-memory samples, bounded pan, and center-preserving discrete zoom. |
| `b036_train_canvas_hex_entry` | pending NumberInput / existing hex parsers | Uses direct ASCII callbacks for draft editing, then parses and atomically commits three bytes while retaining last valid value on failure. |
| `b036_train_canvas_orientation_inspector` | pending view stack keyboard handling | Captures ViewPort's post-remap keys for a configured vertical orientation and distinguishes hardware from software sequence sources. |

No scenario expects particular display pixels or a mocked GUI callback.
