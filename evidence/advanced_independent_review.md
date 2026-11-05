# Independent review of the advanced hardware experiment

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

## App selection

Flipp Pomodoro at `f274d47cde1d376207d36039ff9111afc1c65330` is the preferred subject. The MIT source has three SceneManager screens (timer, configuration and statistics), settings save and discard, and timer and notification events. Chess has a broader game engine and an FEN save, but its player settings are held in memory. It also brings a speech component and a larger stock SDK compatibility surface. [Flipp Pomodoro source](https://github.com/Th3Un1q3/flipp_pomodoro/tree/f274d47cde1d376207d36039ff9111afc1c65330) · [Chess source](https://github.com/xtruan/flipper-chess/tree/f850ffbc6d8ca9c9e12c3a2bab16d5cbb009365e)

The settings file stores four one-byte fields in order (focus, short break, long break and buzz mode). Default values are 25, 5, 30 and 1. The reader also accepts a three-byte predecessor and defaults its missing buzz mode to Once. A four-byte readback plus the settings view after a graceful exit and relaunch distinguishes a persistence check from in-memory UI state.

Slide mode (0) automatically completes an expired stage and can send the next stage's sound. Flash (3) silently blinks the backlight at expiry and waits for Right to acknowledge. Settings entered and then discarded adjust the stage start timestamp by the time spent in configuration. The statistics screen's Resume label returns to the timer screen. The source does not make that screen pause the wall clock. A skip before expiry must leave the focus completion count unchanged.

The stock app submits Dolphin progress deeds on launch and focus completion. Suppressing these in the fixture confines persistent effects to the owned app namespace. Configuration and statistics returns add a scene to the manager history with `scene_manager_next_scene`. Cross-launch heap snapshots can observe recovery after exit, while snapshots within one launch would answer a separate question about repeated in-app scene changes.

Review phase recorded here is source selection. This reviewer issued no device commands.

## Source, build and namespace checks

The official catalog lists Flipp Pomodoro and its manifest uses an alternate packaging repository. The experiment uses the author repository revision identified above. [Official catalog manifest](https://github.com/flipperdevices/flipper-application-catalog/blob/main/applications/Tools/flipp_pomodoro/manifest.yml)

Independent comparison found 42 vendored files identical to the pinned author Git blobs. The final staged input manifest matched all 39 files by size and SHA-256. The final receipt matched the manifest, FAP and build log. uFBT APPCHK reported target 7 and API 88.2. The FAP was 32,860 bytes with SHA-256 `10f4bd38583def94efdd2e93458a8a219cf2d5dece90fa4ea9c3f5f109731e12`. The final isolation diff is limited to app and icon names, the settings directory, suppression of Dolphin deeds and a focus completion log in place of the reward log. [Final build receipt](../hardware/experiments/flipp_pomodoro/builds/official_1_5_1_final/build.json) · [Isolation diff](../hardware/experiments/flipp_pomodoro/isolation.diff)

The fixture namespace tests passed independently (31 tests). They exercise path containment, invalid root configuration, nonrecursive deletion, refusal to remove nonempty directories and post-delete absence. The full offline suite passed (149 tests).

## Live run v1

All 151 indexed artifacts matched their recorded SHA-256 and size. All 22 screenshots matched the raw 1,024-byte framebuffers pixel for pixel. The report records 218 completed steps and 24 successful assertions, followed by an error during the fifth repeat launch.

The screens show the default 25/5/30 minute settings with Once, the saved 1/2/3 settings with Slide, a temporary unsaved Focus edit to 2 and a reopened Focus setting of 1. All seven configuration readbacks contain `01 02 03 00`. Between the Focus 00:58 and Short Break 01:52 screens, the report has three consecutive CLI log windows spanning 66.13 seconds with no button steps. The third window contains one `Focus stage completed` log from the app. The statistics screen showed one completed pomodoro, Left opened the guide, and Right from statistics resumed Short Break. Two Right presses at separate points skipped into Focus and then Short Break. The final count stayed at one. The first repeated lifecycle also shows statistics with zero, the guide and settings.

Four repeat cycles completed, exited to the idle loader and preserved the settings. Idle free heap was 135,760 bytes before the app, 135,672 after the primary exit and 135,664 to 135,680 after the four repeat exits. These samples describe the observed process lifecycle. They do not establish absence of a leak.

During the fifth repeat launch, the raw transmit stream records a launch request and stop-session request. The final receive bytes include the remote FAP MD5, successful empty replies for command IDs 4 and 5, and an empty command-zero error response with status 2. The expected CLI prompt is absent. The host reported a boundary timeout and an unknown protocol mode. The session's final event records lease release. This run did not reach migration or truncated-file fallback and produced no teardown receipts. It does not establish what caused the transport failure. [Live v1 report](pomodoro_live_v1/report.json)

A new read-only claim observed `Pomodoro Verify` running. Recovery then matched the full installed FAP against the prior install digest before sending two Back gestures. The idle loader was confirmed. The only config file matched `01 02 03 00` and was removed with verification. The now-empty owned directory and the exact FAP were removed and their absence verified. All 25 indexed recovery artifacts match their hashes and sizes. Both downloaded FAP copies are byte-identical to the final build. The recovery report links the original report by its verified SHA-256 and records a clean release in CLI mode. [Recovery probe](pomodoro_recovery_probe/operation.json) · [Recovery cleanup report](pomodoro_recovery_cleanup/report.json)

## RPC wake fix

The pinned firmware sends the stop acknowledgment before it invokes the CLI transport's close callback. That callback sets the close flag that the receive loop checks after its blocking pipe read. This ordering and the v1 command-zero decode error are consistent with the first wake byte reaching the decoder before the flag is set. The wire capture shows the error and missing prompt. It cannot measure the device's internal thread schedule. [Pinned stop handler](https://github.com/flipperdevices/flipperzero-firmware/blob/9e810dc3/applications/services/rpc/rpc.c) · [Pinned CLI transport](https://github.com/flipperdevices/flipperzero-firmware/blob/9e810dc3/applications/services/rpc/rpc_cli.c)

The host fix sends at most one additional NUL under the original deadline after an acknowledged stop and still requires the exact prompt. It remains in an unknown mode on failure. Tests verify a single NUL on the ordinary path, decode error and a fragmented prompt on retry, retry exhaustion, and rejection of a mismatched stop reply without any wake. I independently reran the full offline suite after the fix (152 passed).

## Live run v2

The second run reproduced the initial, configured and discarded settings screens. Its raw transmit tail shows Ctrl-C after the third `log debug` command. The receive stream ends after that window's log startup header. It contains neither the completion message nor the expected prompt. The failed cancel artifact is empty. This is a CLI log cancellation failure, separate from the observed v1 RPC stop boundary failure. No final campaign report was available when reviewed. [Failed log capture](pomodoro_live_v2/0030-logs-failed.bin) · [Raw receive](pomodoro_live_v2/0031-serial-rx.bin) · [Raw transmit](pomodoro_live_v2/0032-serial-tx.bin)

The second recovery report uses v1's archived ownership and install receipt and verifies the current installed FAP byte for byte before navigation. I rehashed all 25 recovery artifacts and checked both downloaded FAP copies against the final build. It confirms the idle loader, the config's `01 02 03 00` bytes and removal, absence of the empty data directory and the FAP, and clean lease release. [Second recovery cleanup](pomodoro_recovery_cleanup_v2/report.json)

The host reconstructed a summary from surviving evidence and identified a separate error-serialization defect. The prior `as_dict()` returned the exception's mutable details by reference. Adding a cleanup snapshot of the same exception could make the details point to themselves. The fix deep-copies the snapshot and attaches captured log bytes before snapshotting, so both error records retain their artifacts. The full offline suite passed (153 tests). As a negative control I replaced only `as_dict()` in a test subprocess with the previous aliasing implementation. The new regression then failed at `json.dumps` with `ValueError: Circular reference detected`. This verifies the serialization fix and leaves the underlying CLI cancellation failure unresolved. [Reconstructed v2 summary](pomodoro_live_v2/failure_summary.json)

## Live run v3

All 33 automated assertions passed across 280 completed steps. I independently recomputed sizes and SHA-256 values for all 224 indexed artifacts and compared all 25 PNGs pixel for pixel with their raw framebuffers. Visual review confirms the defaults, save and discard, settings after relaunch, the statistics and guide views, both manual skips and unchanged completion count, and the fifth relaunch settings.

Focus showed 00:59 before the natural expiry and Short Break showed 01:58 after it. The only step between the two screenshots was one 60.16-second CLI capture with no input gestures. Its raw log records one app-generated `Focus stage completed` event. The statistics view showed one completion, and still showed one after two manual skips.

All five repeat lifecycles returned to an idle loader and retained `01 02 03 00`. The migration screen shows the seeded 2/3/4-minute values with Once, and save upgraded `02 03 04` to `02 03 04 01`. The truncated `63 63` file produced the same defaults screen as a fresh install and kept its original bytes until cleanup. Idle free heap was 135,784 bytes before the run and ranged from 135,688 to 135,736 across the five repeat exits. These observations do not establish a leak bound.

Of 43 successful RPC-to-CLI transitions, 38 used one wake and five used the bounded retry. Each of the five retry receipts contains the exact CLI prompt and no decode-error bytes. The run establishes successful fallback handling in these transitions. It does not identify which device-side timing led to each retry.

The cleanup verified removal of the exact truncated config, absence of the now-empty fixture directory, and removal and absence of the FAP after a byte-for-byte readback against the final build. The loader was idle and the lease released in CLI mode, with no cleanup or teardown errors. The v3 evidence meets the scoped hardware checks reviewed here. The separate v2 cancellation cause remains unresolved. [Live v3 report](pomodoro_live_v3/report.json)
