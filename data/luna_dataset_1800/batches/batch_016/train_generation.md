# Batch 016 TRAIN generation report

Authored 12 source-grounded candidates, four in each newly registered TRAIN service family. The examples follow the task briefs in `train_specs.md`; each contains a complete external `.fam` manifest and C entry point. They are synthesis/API-use tasks, not compiler-repair tasks.

## Candidate inventory

| Family | IDs | Behavior |
|---|---|---|
| `service_power_readonly_telemetry` | `b016_train_power_01`–`04` | Separate battery status fields; guarded capacity-derived ratio; labeled independent charger/fuel-gauge readings; distinct USB, battery, and configured charge-limit summary. |
| `service_adc_sampling_conversion` | `b016_train_adc_01`–`04` | On-die temperature sample; VBAT conversion; VREFINT conversion; ordered temperature and VBAT measurements in one acquired handle lifetime. |
| `service_rtc_readonly_diagnostics` | `b016_train_rtc_01`–`04` | Boot/fault/failure summary; defensive logging enum report; explicit non-sensitive flag inventory; defensive heap-tracking mode report. |

## Provenance and checks

- Generator metadata records `gpt-6-luna`, medium effort, native authored method, and observed session ID `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.
- Sources are restricted to each assigned registry family: the pinned power header/implementation, ADC header/implementation, or RTC header/implementation at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`.
- Source SHA-256 and Git blob hashes are copied from the authoritative corpus manifest. All selected files are GPL-3.0.
- The author helper checks candidate ID uniqueness, answer file presence, entry point and manifest identity, static helper references, and prohibited RTC targets. All 12 passed these structural preflights.
- ADC uses the exported 16 MHz synchronous clock and 640.5-cycle sampling enum; the source comment documents a minimum 5 us for temperature and 12 us for VBAT. The chosen interval satisfies both minima. Each normal acquired-handle path releases the handle once.
- RTC mappings have default unknown cases and do not index arrays by persistent enum values. No date/time, timestamp, alarm, Version, LFS fingerprint, PIN value, or Lock flag target is present.
- Power and ADC live readings are presented as device readings without fixed-value assertions. Separate getter meanings and units remain labeled.

No SDK build or hardware execution was performed. This report makes no claim about physical readings or on-device runtime behavior; serialized compilation and independent review remain with the assigned reviewer.
