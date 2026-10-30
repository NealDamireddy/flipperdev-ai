# Batch 077 authoring report

Candidate JSONL SHA-256: `d592acb0b48774ad3dbbfcdf37db71bf92a9833a86c05ca40267861f672229e4`. One complete TRAIN app was authored.

## Novelty card

- `b077_train_number_scaled_measurement_commit` edits a micrometers-per-tick calibration and transactionally converts four raw readings into tenths of a millimeter using nearest-integer rounding. It checks the complete output set before publishing any part of the new scale. The nearest selected GUI matches were B033’s additive correction filter and proportional slot partition: neither performs fixed-point measurement conversion or rejects a whole derived batch on a display-domain overflow.
- The selected inventory already covers dependent VariableItem constraints and draft commit/cancel (B010/B018), staged NumberInput threshold and capacity updates (B033), and ByteInput checksum plus explicit commit/cancel (B010). Those suggestions were not repeated. Search-filtered Submenu is a possible further gap, but would add TextInput and Submenu composition without a matching module-only host oracle; this batch stays with the registered NumberInput target and its source/SDK review path.

## Source grounding and verification

The candidate uses only the accepted NumberInput application source bindings and exact pin `d3f89dfe2ef6b01839201598e9be1590cba80322` (Momentum-Firmware, GPL-3.0). The implementation follows `number_input_set_result_callback`’s `NumberInputCallback(void*, int32_t)` contract, holds callback state through ViewHolder detachment, and frees the NumberInput after detaching. The pure conversion checks use uint64_t multiplication, nearest-integer rounding, and a staged output array; fixed expected vectors cover scales 250 and 1, while scale 5000 rejects the full result set without modifying committed values.

RawCandidateSeed schema validation passed 1/1; candidate IDs are unique. Generator metadata is native gpt-6-luna medium, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. No GUI runtime, device behavior, host GUI test, or SDK build is claimed; the independent reviewer owns source/SDK acceptance. Selection snapshot: `export_auto_d78b843ccd61b5c3` (533 accepted at authoring).

## Immutable revision 2 note

Reviewer identified that revision 1 divided micrometers by 1000 while labeling the results tenths of a millimeter. Revision 2 uses the correct conversion `(ticks * micrometers_per_tick + 50) / 100`, reduces the final sample from 3,000,000 to 300,000 ticks so the stated baseline scale remains within the supported range, and updates all expected vectors and explanatory wording. The exact candidate ID and source provenance are unchanged. Revision 1 remains untouched. Independent arithmetic confirms scale 250 -> `{0, 250, 3125, 750000}`, scale 1 -> `{0, 1, 13, 3000}`, and scale 5000 produces 15,000,000 tenths-mm for the final sample, above the 1,000,000 limit.

Revision 2 candidate JSONL SHA-256: `f06f6d34b52e3840f7780edea36b82016fd474826b165642a3829fe0b9d8d5bd`. The GUI host runtime is unavailable; no firmware SDK build is claimed.
