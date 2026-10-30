# Batch 009 holdout generation report

Authored natively with gpt-6-luna, medium effort, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`. Ten integrated application scenarios were authored across same-split registered families: four validation telemetry/configuration tasks compose PubSub with lookup and (where needed) float comparison; one validation packet-assembly task composes Semaphore with BitBuffer; three test palette workflows compose EventFlag with color conversion; and two test diagnostic-export workflows compose version metadata with Heatshrink compression.

The previous holdout candidates, including pending batch007, were read for overlap avoidance. The pinned source implementations were reread for the targeted behavior, and each source path, blob SHA, and SHA-256 was checked against commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. All source provenance records GPL-3.0. Each row contains a complete standalone app entry point and `application.fam`, a substantive task prompt and rationale, and complete provenance for all targeted source paths. No build or compilation was run; no row was self-accepted. Independent review remains required.

## Validation

- `b009_val_telemetry_01`: a staged PubSub measurement is routed by exact channel ID, then compared against its channel’s reference with the float equality API.
- `b009_val_telemetry_02`: a sparse, unknown published ID is rejected without mistaking the lookup API’s zero sentinel for a valid profile.
- `b009_val_telemetry_03`: sequential published samples for a configured channel are classified as stable or drifting after callback return.
- `b009_val_telemetry_04`: a published calibration request is accepted by the candidate-relative one-percent profile lookup, then canonicalized only if it differs under the stricter relative-epsilon comparison.
- `b009_val_frame_01`: a leased BitBuffer assembles a byte from two bit fragments across the partial-byte boundary, then is reset before its semaphore slot is returned.

## Test

- `b009_test_palette_01`: profile and sample flags gate HSV-to-RGB rendering; completion is set only after an RGB comparator confirms the palette output.
- `b009_test_palette_02`: a readiness snapshot drives RGB-to-HSV profile validation; matched ready bits clear while an unrelated UI state bit remains.
- `b009_test_palette_03`: a two-channel readiness snapshot routes both samples through distinct red/green RGB-to-HSV branches and verifies both profiles.
- `b009_test_diag_01`: build-derived version/hash/branch fields are serialized and round-tripped through buffered Heatshrink compression without hard-coded metadata.
- `b009_test_diag_02`: a repeated build identity record is compressed and decoded through the raw Heatshrink streaming API after removing the four-byte wrapper header.

All PubSub callbacks only copy to stack-owned staging state; no callback reenters PubSub while `publish` holds its internal mutex. Semaphore operations use zero-time calls and no threads. EventFlag operations are synchronously satisfied. The Heatshrink rows use only `CompressTypeHeatshrink`; version custom-name APIs are not used. Ten tasks were retained because each has an integrated application flow; no further variations were added to fill the sixteen-row ceiling.
