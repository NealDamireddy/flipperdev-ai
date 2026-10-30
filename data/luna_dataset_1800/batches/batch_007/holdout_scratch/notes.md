# Batch 007 holdout notes

- Read `data/luna_dataset_1800/holdout_spec_review_v1.json` and actual pinned headers/implementations for all six registered groups before authoring.
- PubSub `publish` invokes callbacks under its internal mutex. All callbacks only record/update local context and never call PubSub operations. Every subscription is removed before free; no pointer is used after unsubscribe.
- `value_index_int32`, `value_index_uint32`, and `value_index_bool` use exact equality and return the first match. Zero is shared by no-match and index-zero match. `value_index_float` uses `fabsf(candidate * 0.01f)`.
- `float_is_equal` compares `fabsf(a-b)` against `FLT_EPSILON * fmaxf(fabsf(a),fabsf(b))`. Inputs avoid NaN, infinity, subnormals, and build-specific behavior.
- Manchester first/same/transition/finish semantics and decoder table outputs were read directly. Encoder and decoder sources remain together under the one test family.
- `compress_alloc` accepts only Heatshrink in the pinned implementation. Buffered streams carry a four-byte header; `compress_decode_streamed` expects raw codec bytes. The raw fallback row does not ask the decoder to process the fallback form. Gzip is not exercised.
- Version examples use exported getters only. They avoid custom-name accessors and generated build-specific strings except for comparing explicit and NULL handle paths.
- `author.py` writes the holdout JSONL from the source provenance already recorded in the pinned expansion proposal and registered family split. No SDK build or compilation was run.
