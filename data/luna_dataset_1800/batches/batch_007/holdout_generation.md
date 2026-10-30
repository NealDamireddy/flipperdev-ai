# Batch 007 holdout generation report

Authored natively with gpt-6-luna, medium effort, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`. This batch contains 24 new existing-family candidates: four each for validation families `scale_pubsub_dispatch`, `scale_value_index_lookup`, and `scale_float_equality`; and test families `scale_manchester_codec`, `scale_heatshrink_compression`, and `scale_firmware_version_metadata`.

The author read `holdout_spec_review_v1.json`, the registered source assignment, and the pinned implementation and headers for all six families. Each row has a substantive prompt and rationale, complete standalone C `main.c` plus `application.fam`, and full pinned source-path, blob-SHA, SHA-256, and GPL-3.0 provenance. All source SHA-256 values and blob identifiers were checked against the pinned checkout. Same-split registry assignments were preserved.

## Validation scenarios

- `b007_val_pubsub_01`: synchronous fan-out to distinct callback behaviors with independent contexts.
- `b007_val_pubsub_02`: unsubscribe one subscriber and confirm only the remaining subscription observes publication.
- `b007_val_pubsub_03`: publish safely with an empty list, then subscribe and reuse the object.
- `b007_val_pubsub_04`: register one callback twice with separate contexts; remove one registration while the other remains active.
- `b007_val_value_index_01`: signed integer exact match versus nearest nonmatch, including the ambiguous zero sentinel.
- `b007_val_value_index_02`: exact unsigned match with duplicates near `UINT32_MAX`; first match wins.
- `b007_val_value_index_03`: float array lookup uses one percent of each candidate value, not `FLT_EPSILON`.
- `b007_val_value_index_04`: boolean exact lookup returns the first matching nonzero index.
- `b007_val_float_equal_01`: exact positive, negative, and zero equality versus zero/nonzero inequality.
- `b007_val_float_equal_02`: one representable step at 1.0 is accepted; two steps are outside the relative bound.
- `b007_val_float_equal_03`: near-zero comparisons receive a relative bound, not a fixed absolute epsilon.
- `b007_val_float_equal_04`: one versus two ULPs at a larger finite magnitude exercise scale-sensitive tolerance.

## Test scenarios

- `b007_test_manchester_01`: first-bit polarity selects the corresponding short pulse.
- `b007_test_manchester_02`: a same-bit continuation emits a short pulse and returns false.
- `b007_test_manchester_03`: a transition emits a long pulse and returns true; finish returns the terminal short pulse and resets the step.
- `b007_test_manchester_04`: decoder transitions produce valid one and zero bits with their expected next states.
- `b007_test_heatshrink_01`: header-bearing Heatshrink encode/decode roundtrip for repeated data.
- `b007_test_heatshrink_02`: incompressible three-byte input selects the raw fallback marker and size.
- `b007_test_heatshrink_03`: raw icon decode returns a pointer to bytes immediately after its marker.
- `b007_test_heatshrink_04`: streamed decoder receives raw Heatshrink bytes after removal of the four-byte buffered wrapper header.
- `b007_test_version_01`: current-handle identity and explicit-versus-NULL access for hash and branch.
- `b007_test_version_02`: version and build-date getter paths agree without hard-coded build metadata.
- `b007_test_version_03`: pinned `version_get_gitbranchnum` implementation returns the constant string `"0"` for either handle form.
- `b007_test_version_04`: target, dirty, firmware origin, and Git origin getters agree between explicit and NULL handles.

All PubSub callbacks avoid reentering PubSub because `publish` calls them while holding its internal mutex. The Manchester encoder and decoder remain in the single test family. Heatshrink examples use only `CompressTypeHeatshrink`; no Gzip behavior is assumed. Version custom-name getters/setters are excluded because they are not exported by the F7 API oracle. Candidate rows have not been compiled or self-accepted; independent review remains required.
