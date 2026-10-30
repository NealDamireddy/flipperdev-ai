# Batch 016 TRAIN service pilot task specifications

Status: source-reviewed task briefs only. These are not candidate answers and do not register new sources. Use the already registered families and exact split assignments in `family_registry.json`.

## Shared author constraints

- Pin all answers to the registered family source paths and the existing F7 API oracle. All listed upstream files are GPL-3.0 under the pinned repository recorded in `train_service_expansion_review_v1.json`.
- Include complete standalone app source and manifest using only exported SDK APIs. Do not invent host readings or assert fixed device state. The pipeline proves compilation/provenance; it does not run firmware on hardware.
- Keep target behavior within the assigned family. In particular, RTC tasks below are non-time diagnostics: do not read or set `DateTime`, timestamps, alarms, locale formats, or call any `datetime_*` function. Do not include `lib/datetime` as a target source. Never access the RTC PIN-value register or expose lock/PIN state.
- Do not author region-band or Sub-GHz tasks in this batch.

## `service_power_readonly_telemetry` — TRAIN

Target source files: `targets/furi_hal_include/furi_hal_power.h`, `targets/f7/furi_hal/furi_hal_power.c`.

### PWR-01: Keep battery status fields independent

Build a read-only status report containing gauge-health status, predicted remaining-charge percentage, battery-health percentage, charging status, and charge-complete status as distinct values. Do not infer one boolean or percentage from another. Use only the corresponding exported getter functions.

Review checks: Getter names and return types match the pinned header; the report labels remaining charge separately from battery health; it makes no assertion about the current device values.

### PWR-02: Compute a guarded capacity ratio

Read remaining, full, and design battery capacity in mAh. Compute a separate remaining/full ratio only when full capacity is nonzero; use an intermediate wide enough to avoid overflow when scaling by 100. Report the original mAh values as well as the computed ratio.

Review checks: Handles zero full capacity before division; does not substitute `furi_hal_power_get_pct()` for the ratio; does not claim the computed ratio equals the gauge’s predicted percentage.

### PWR-03: Label charger and fuel-gauge measurements

Read battery voltage, current, and temperature once for each documented `FuriHalPowerIC` source (`FuriHalPowerICCharger` and `FuriHalPowerICFuelGauge`). Keep source labels and units V, A, and C with their corresponding values.

Review checks: Calls the source-parameterized getters with both declared enum values; does not expect the independent live samples to match; does not claim a synchronized or atomic snapshot.

### PWR-04: Separate USB, battery, and configured charge-limit readings

Create a read-only input summary from USB voltage, battery voltage, and battery charge-voltage limit. Label all three values in volts and keep each getter’s meaning distinct.

Review checks: Uses the documented getters and units; does not treat the configured charge limit as a measured battery value or impose a hardware-independent threshold.

## `service_adc_sampling_conversion` — TRAIN

Target source files: `targets/furi_hal_include/furi_hal_adc.h`, `targets/f7/furi_hal/furi_hal_adc.c`.

### ADC-01: Sample and convert the on-die temperature channel

Acquire one ADC handle, configure an exported scale/clock/oversampling/sampling-time combination with at least 5 microseconds of sampling time, read `FuriHalAdcChannelTEMPSENSOR`, convert with `furi_hal_adc_convert_temp`, and release the handle on every normal exit.

Review checks: Uses the temperature-specific converter and minimum sampling time; handle lifetime is balanced; output is labeled in C without an asserted physical value or precision guarantee.

### ADC-02: Sample and convert the VBAT channel

Acquire a handle, configure at least 12 microseconds of sampling time, read `FuriHalAdcChannelVBAT`, convert with `furi_hal_adc_convert_vbat`, and release the handle on every normal exit.

Review checks: Uses the VBAT-specific converter and sample-time minimum; labels returned value in mV; makes no fixed battery-voltage, accuracy, or calibration claim.

### ADC-03: Use the VREFINT conversion path

Acquire/configure a handle, sample `FuriHalAdcChannelVREFINT`, and pass the raw value to `furi_hal_adc_convert_vref`. Present the returned reference measurement without a fixed expected reading.

Review checks: Does not use the general voltage converter for VREFINT; follows acquire/configure/read/release lifecycle; avoids unsupported calibration claims.

### ADC-04: Sequence temperature and VBAT with channel-appropriate conversion

In one bounded measurement routine, configure a sampling time satisfying both documented internal-channel minima, read temperature and VBAT in a clear sequence, use `furi_hal_adc_convert_temp` for the temperature sample and `furi_hal_adc_convert_vbat` for the battery sample, then release the handle.

Review checks: Correct conversion function per channel, sample time at least 12 microseconds for the shared configuration, no stale raw-value reuse, and no assertion that dynamic readings match constants.

## `service_rtc_readonly_diagnostics` — TRAIN, non-time scope only

Target source files: `targets/f7/furi_hal/furi_hal_rtc.h`, `targets/f7/furi_hal/furi_hal_rtc.c`.

### RTC-01: Build a safe boot and diagnostic summary

Read boot mode, raw fault data, and PIN-failure count using the exported diagnostic getters. Map known boot modes safely and show an unknown fallback for unrecognized persistent values. Do not read the PIN-value register or present PIN/lock state.

Review checks: Read-only getters only; no assumed persistent values; no use of setters or `FuriHalRtcRegisterPinValue`.

### RTC-02: Render logging configuration defensively

Read log device, baud rate, and log level. Convert only recognized device and baud enum values to labels; show an explicit unknown/reserved fallback for other stored values. Keep raw level distinct from the device and baud fields.

Review checks: Bounds/enum validation occurs before indexing any mapping table; does not change logging configuration; no fixed device defaults are asserted.

### RTC-03: Report selected non-sensitive persistent flags

Create separate booleans using `furi_hal_rtc_is_flag_set` for an explicit allowlist such as Debug, StorageFormatInternal, C2Update, HandOrient, LegacySleep, StealthMode, and RandomFilename. Do not include `FuriHalRtcFlagLock` or infer that flags are mutually exclusive.

Review checks: Each flag is queried independently; the allowlist is explicit; no setters, lock flag, PIN value, or security-state claim appears.

### RTC-04: Describe the heap-tracking mode with an unknown fallback

Read `furi_hal_rtc_get_heap_track_mode` and render one of the declared None, Main, Tree, or All modes. Preserve a safe unknown-value path for unrecognized persistent state.

Review checks: Uses only the getter; handles every declared enum member and unknown values without out-of-range table access; does not enable or change tracking.

## Technical provenance and limits

The API names, signatures, sample-time constraints, units, enums, source hashes, export status, and family/split boundaries are documented in `train_service_expansion_review_v1.json` and the pinned source files. For RTC, `furi_hal_rtc.h` includes `datetime/datetime.h`, but that is dependency context only; date/time behavior remains validation-owned and prohibited as a target here. Source review and SDK compilation cannot establish actual device measurements, runtime scheduling, or physical behavior.
