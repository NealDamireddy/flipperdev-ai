# Batch 013 holdout authoring report

Authored 7 source-backed candidates across four of the six reviewed heldout families: two `scale_value_index_lookup` validation cases, one `scale_float_equality` validation case, two `scale_manchester_codec` test cases, and two `scale_heatshrink_compression` test cases. PubSub and version metadata were skipped because the already reviewed rows cover their distinct public contracts without meaningful room for additional nonduplicate behaviors. The batch was kept below the possible 12-row cap rather than filling it with repetitions.

All rows bind to Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, include per-file Git blob IDs and SHA-256 values, GPL-3.0, the actual native Luna session ID, and complete `.fam` plus C source. The selected public functions are exported in the pinned F7 `api_symbols.csv`.

## Scope and review notes

- Value-index rows cover first-match precedence when two candidate-relative windows overlap and the zero candidate's zero-width tolerance. Code avoids direct math calls.
- The float row uses only standard `NAN` and `INFINITY` value macros, not math calls or representation aliasing, and characterizes the exact source formula including its non-finite and signed-zero outcomes.
- Manchester rows cover decoder reset's no-bit behavior and the encoder's `advance` return as the caller's input-consumption signal.
- Heatshrink rows use only Heatshrink. They pass raw codec bytes after the four-byte buffered wrapper, test short compressed-input callback reads, then test forward seeking over more than one decode output buffer and verify `tell`.
- Static reader callbacks are used in both compression apps. No unused static helper remains.

No build or runtime check was performed. Independent pipeline and semantic review remain required.
