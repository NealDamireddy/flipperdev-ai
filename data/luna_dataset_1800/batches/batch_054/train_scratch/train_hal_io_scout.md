# TRAIN HAL speaker, PWM, and GPIO polling source scout

## Scope and collision check

Reviewed the pinned Momentum-Firmware checkout at commit `d3f89dfe2ef6b01839201598e9be1590cba80322` (GPL-3.0, root `LICENSE` SHA-256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`). Current selected export at scout time: `export_auto_dbfcbb332ea8939e`, 484 accepted rows, manifest SHA-256 `a848aea9f8bcf0d2691acb083580579769dbbaa8337dc7bd2a2c0191fae15caa`; registry SHA-256 `a28e9b967c3a87b2fd9c96b9dc11d5ecfbd4a8120672d999a08711b9e5d18724`.

No current selected row targets speaker or PWM source files. GPIO/resource headers are already TRAIN-bound as SPI/UART support in `b020_train_spi_01`, `b020_train_spi_02`, `b025_train_spi_01`, `b020_train_uart_01`, and `b020_train_uart_02`; the source-family target in those rows is still external SPI or controlled UART. Treat this overlap as same-split HAL plumbing, not a new test/validation source. A scan of selected train/validation/test source bindings found no non-TRAIN binding for the proposed GPIO/resource files, and no speaker/PWM candidates. Existing registry families also include the broader HAL I2C/SPI/UART and read-only power/ADC/RTC groups, but not these target behaviors. All proposed headers are present as `Header,+` in `targets/f7/api_symbols.csv`; the exported function declarations are enumerated below. No firmware source or registry changes were made.

## Proposed family: `service_hal_speaker_owned_playback` (TRAIN)

**Primary source paths and hashes**

- `targets/furi_hal_include/furi_hal_speaker.h`: SHA-256 `b69871d9c05bcd6bd776708669423252719d20fc6051b501cdadf3f225b7002d`, Git blob `825a44e04edb1d2acb32045ad87544b6d5dd7049`.
- `targets/f7/furi_hal/furi_hal_speaker.c`: SHA-256 `546e6bbc40b5b7ea3475ac57eeb573c8bd69dc3f5a7f0038181bc1455f2aeef1`, Git blob `65b517b9eebc610dbc4cb1bfaaec2d3ecdada257`.

API export evidence: `targets/f7/api_symbols.csv` SHA-256 `a2bdb9893ba57ac6ccc4eae2e66ab201fa84f48508347f4c52685cfb3c3a8d4f`. Public exports include `furi_hal_speaker_acquire(uint32_t)`, `furi_hal_speaker_is_mine()`, `furi_hal_speaker_release()`, `furi_hal_speaker_start(float,float)`, `furi_hal_speaker_set_volume(float)`, and `furi_hal_speaker_stop()`. `init/deinit` are marked private, so examples should not call them. Implementation support includes GPIO/resource, bus, power, and Furi mutex/thread code; these are dependencies of speaker ownership/resource control, not candidate target behavior.

**Potential distinct workflows**

1. Attempt a zero-timeout or bounded ownership acquisition; branch cleanly on false and release only after successful acquisition.
2. Parse a bounded note schedule into locally validated positive frequencies, finite volume values in `[0,1]`, and durations before acquiring; play, stop between notes as needed, then release on every acquired path.
3. Change volume on an owned active note, then stop/release, preserving a small app-side state that prevents calling speaker operations after release.
4. Replace a currently owned cue with a second validated cue while preserving the single ownership lifetime; show every branch stops before release.
5. Demonstrate contention as a recoverable `acquire(timeout)` failure: retain caller state, do not stop/release another owner's speaker, and retry only through a bounded app-level path.

**Constraints / runtime evidence**

The HAL uses an ownership mutex, enters power insomnia and enables TIM16/GPIO on acquire, and stops playback/disables resources on release. Calls are hardware-dependent; source/SDK review only, no host runtime assertion that sound was emitted or measured. Never assert exact acoustic pitch, loudness, or timing. Caller must only start/set volume while owning the speaker and must release after successful acquire.

## Proposed family: `service_hal_pwm_external_output_control` (TRAIN)

**Primary source paths and hashes**

- `targets/f7/furi_hal/furi_hal_pwm.h`: SHA-256 `c6fda16b14122ca82231d5d41bf6bd2e3599738b4f3190e2b02c5d2613775b82`, Git blob `30a5467d2382ea9ff4721ae5b37770f159fe17e6`.
- `targets/f7/furi_hal/furi_hal_pwm.c`: SHA-256 `f8603309c01f7615841573ccf6118c338d20d3bc3fc535fa984288a8de333e2b`, Git blob `4828cefbb9f37ea294ffa44690e77a7c3f2d53c0`.
- Support `targets/f7/furi_hal/furi_hal_resources.h/.c` pins the output enum to external PA7/TIM1 and PA4/LPTIM2; hashes `0f30bb17d854575837514a2e0f5f19bbfe9035e32e0214cc1a71656d03dbb7ac` / `71dfd2f6b9ee75fd12968b8cfe8184c99b70253fea9e42e05cff29c4c05a6200`.

API export evidence is the same `api_symbols.csv` hash above. Public exports: `furi_hal_pwm_start(FuriHalPwmOutputId,uint32_t,uint8_t)`, `furi_hal_pwm_set_params(...)`, `furi_hal_pwm_stop(FuriHalPwmOutputId)`, `furi_hal_pwm_is_running(FuriHalPwmOutputId)`. Header exports enum values `None`, `Tim1PA7`, and `Lptim2PA4`.

**Potential distinct workflows**

1. Validate a bounded profile (`channel`, positive frequency, duty `0..100`) before any HAL call; start only a recognized external channel and always stop it during cleanup.
2. Retune frequency/duty of an already-running valid channel and check the HAL running-state before/after without claiming measured waveform frequency.
3. Select PA4 versus PA7 from a validated profile, ensuring the inactive previous output is stopped before switching ownership of the app's external output.
4. Parse a sequence of output profile records into a staged plan, reject a zero frequency, duty above 100, or unknown enum before changing hardware state, and preserve the last accepted profile.
5. Implement an explicit output-state machine (off/active/retune/cleanup) that ignores invalid transitions and calls only the corresponding exported HAL API.

**Constraints / runtime evidence**

The implementation supports only two channel identifiers; unknown values call `furi_crash()`. `set_params` asserts `freq > 0`; it does not validate duty, so callers must reject values above 100. It writes a physical external connector pin. No board output, connected device, exact measured frequency/duty, or hardware state will be claimed from source or compilation. Compile/source review only; keep frequencies within sensible, source-reviewed ranges and test input guard behavior independently of hardware.

## Proposed family: `service_hal_gpio_external_input_polling` (TRAIN)

**Primary source paths and hashes**

- `targets/f7/furi_hal/furi_hal_gpio.h`: SHA-256 `ec3a79fb7f13dca7a296d20ff492134cba322a42f11c1bed360ded197864578c`, Git blob `9e78872bbc6d0bae806a87d22aae42ed02665bb1`.
- `targets/f7/furi_hal/furi_hal_gpio.c`: SHA-256 `15fe91a11d5b262341a69869a1e232630fd7d0d142d4866428f34c1adcffc181`, Git blob `0104dd8989083cc71b1ae496f248aa71240fcb46`.
- Support `targets/f7/furi_hal/furi_hal_resources.h/.c` as above.

API export evidence: same `api_symbols.csv` SHA-256; header is `Header,+`. Exported configuration calls include `furi_hal_gpio_init`, `furi_hal_gpio_init_simple`, and `furi_hal_gpio_init_ex`; `furi_hal_gpio_read(const GpioPin*)` is an inline exported-header helper. The resource header defines connector pins including PA6, PB2/PB3, PC0/PC1/PC3; PA4/PA7 have PWM function metadata. Use only connector input-mode configurations, never configure outputs or touch debug/internal pins.

**Potential distinct workflows**

1. Normalize active-high and active-low external input levels using an explicit polarity field before updating a logical state bitmask.
2. Debounce one input by requiring a fixed number of identical reads; preserve the prior stable state if the bounded sample sequence disagrees.
3. Poll two external inputs into an edge/change record while keeping each pin's previous and current normalized state independent.
4. Parse a small pin-selection table that permits only enumerated non-debug external input pins and rejects an unsupported name before initialization.
5. Produce a bounded poll summary (stable-high, stable-low, or unsettled) from N samples, without making wall-clock or hardware-input claims.

**Constraints / runtime evidence**

Polling relies on actual STM32 GPIO registers and external wiring. Do not initialize internal/debug, speaker, IR, USB, or shared peripheral pins for these tasks. No host runtime fixture may simulate GPIO reads. State logic can be source-reviewed and unit-checked separately, but that does not establish actual pin levels, electrical behavior, or sample timing on hardware.

## Recommendation

All three targets appear feasible as separate same-split TRAIN groups. Speaker and PWM have the strongest distinct exported API workflows. GPIO polling is a lower-confidence candidate because the public HAL exposes the board register-backed pin type and input configuration, but electrical semantics require external wiring and cannot be host-oracled. Register only after independent source/split review; no examples were generated as part of this scout.
