# Flipp Pomodoro hardware evaluation — 2026-11-04

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

**Accepted scope:** a pinned public app built with uFBT and exercised on the
physical Flipper through the standalone Python harness. The final campaign passed
33 automated checks. Independent review covers the source, build, raw artifacts,
screen semantics, and cleanup; see the [review](advanced_independent_review.md).

Three GPT-6.1 Sol builder roles handled selection/build preparation, harness
support, and independent review. The lead alone operated the serial connection.
Selection considered Chess and 2048 as alternatives. Flipp Pomodoro provided a
bounded increase in complexity: three scenes, settings persistence and migration,
animated views, asynchronous timer completion, notifications, and statistics.

## Source and build

The tested source is the author's [Th3Un1q3/flipp_pomodoro revision
f274d47cde1d376207d36039ff9111afc1c65330](https://github.com/Th3Un1q3/flipp_pomodoro/tree/f274d47cde1d376207d36039ff9111afc1c65330),
with its MIT license. This differs from the catalog's fork revision; the source
actually tested is pinned explicitly. The [experiment](../hardware/experiments/flipp_pomodoro/README.md)
preserves 42 source/license/image files, hashes, isolation diff, staging script,
and selected build receipts. Only the selected build is retained as an active
artifact. The app title is `Pomodoro Verify`.

Adaptations change app/icon identifiers and isolate storage under
`/ext/apps_data/hw_verify_pomodoro`. Dolphin start/win deeds are suppressed and
their log text corrected so the experiment does not award global pet progress.
The timer, settings, notification, and statistics logic is otherwise unchanged.
No app behavior repair was required for the tested flows.

Official firmware 1.5.1 (`9e810dc3`), API 88.2, protobuf 0.25 was observed on the
device. The matching pinned uFBT SDK produced the 32,860-byte FAP:

`10f4bd38583def94efdd2e93458a8a219cf2d5dece90fa4ea9c3f5f109731e12`

The harness verified remote MD5 after upload and before each launch. Cleanup
downloaded the entire installed binary and matched its SHA-256 before deletion.
The exact FAP is committed with the selected [build receipt](../hardware/experiments/flipp_pomodoro/builds/official_1_5_1_final/build.json).
Independent rebuilds may differ in debug-link CRC bytes; bit-identical builds
are not promised.

## Final hardware results

The [final run](pomodoro_live_v3/report.json) completed in 110.8 seconds with
280 recorded steps, 33 passing assertions, 25 screenshots/raw framebuffers, and
224 indexed artifacts. The raw report retains its original pending-visual-review
status; the independent review provides the subsequent visual acceptance.

| Check | Observed result |
| --- | --- |
| Settings UI and lower bound | Focus 1, short break 2, long break 3, Slide mode; exact file bytes `01 02 03 00` |
| Discard unsaved edit | Editing Focus to 2 then Back preserved the saved bytes and restored the settings screen |
| Real asynchronous completion | One continuous 60.16-second CLI window, no RPC input, captured `Focus stage completed`; screen changed to Short Break |
| Statistics and navigation | One completed focus; About/Statistics roundtrip restored the screen; skipping a subsequent active focus did not increase the count |
| Repeated lifecycle | Five relaunches retained settings; three scene roundtrips within each launch; every exit returned to idle |
| Legacy migration | Three-byte `02 03 04` loaded as 2/3/4 with Once mode; Save produced `02 03 04 01` |
| Truncated settings | Two-byte `63 63` loaded default 25/5/30 Once settings; exiting without Save left the file unchanged |
| Teardown | Config removed with hash verification; empty directory and FAP removed nonrecursively and verified absent |

Post-exit free heap during the five repeat cycles ranged from 135,688 to 135,736
bytes, compared with 135,784 before launch. These are observations, not a proof
of leak freedom or an exhaustive stress test. Audio output was not instrumented;
the selected Slide mode may play its normal stage-start notification.

## Harness defects found and remaining limitation

The [first run](pomodoro_live_v1/report.json) verified natural completion and four
repeat cycles, then failed during the fifth launch's RPC-to-CLI transition.
The trace contained a matched stop acknowledgment followed by a command-zero
decode error. Pinned firmware source acknowledges stop before setting the close
flag, supporting an early-NUL wake race. The fix sends one additional NUL only
if the exact CLI prompt is still missing, within the existing deadline. It does
not retry STOP or accept a binary error as a prompt. The final live run exercised
this retry five times across 43 RPC-to-CLI transitions successfully.

A fresh lease recovered the first failure without a physical USB reconnect.
[Recovery evidence](pomodoro_recovery_cleanup/report.json) verifies the current
binary before navigation and removal of its config, directory, and FAP.

The second run encountered a separate CLI log-cancellation timeout after the
third 22-second capture window. Its cause remains unresolved. Attempting to
serialize the error exposed a circular-reference bug in cleanup diagnostics.
Error receipts now deep-copy nested details and preserve the primary failure
and raw artifacts. A regression test fails with the previous implementation and
passes with the fix. The second run has a [host-reconstructed failure summary](pomodoro_live_v2/failure_summary.json),
not a fabricated original report. Its raw traffic and screenshots are retained.
[Second recovery](pomodoro_recovery_cleanup_v2/report.json) again verified cleanup;
it reused the first run's install/namespace provenance and checked the current
full binary and config bytes.

The final campaign uses one continuous 60-second log window to reduce unnecessary
stop/start transitions. Successful cancellation in that run does not establish
that the earlier intermittent failure is fixed. The harness still fails closed
on an unconfirmed CLI boundary. It does not blindly resend Ctrl+C, which could
produce an extra prompt once the shell has resumed. Logging and RPC actions
continue to occupy separate phases.

All 153 offline tests passed, including namespace isolation, empty-directory
cleanup, the captured RPC wake race, failed-boundary behavior, and error-report
serialization. The independent reviewer also ran negative controls against the
old error snapshot behavior.

## Final state and reuse

The device is idle, the serial lease is released, and the final run has no
teardown or connection-cleanup errors. This experiment's app, settings file,
and data directory are all absent. Existing Coach and Counter installations from
earlier work were outside this cleanup. Firmware was not changed.

The [campaign script](../hardware/scripts/pomodoro_hardware.py) refuses existing app/data
paths before installation and attempts scoped cleanup even after failures.
The [recovery script](../hardware/scripts/cleanup_pomodoro.py) handles a recovered connection
using a prior verified install receipt. Run either with a fresh evidence directory.
Evidence stays on the host and is committed locally; no upstream PR or remote
push was performed.

Git implementation milestones: `5806bbd` fixture lifecycle and pinned app campaign;
`b6d82f1` RPC wake fix and recovery tool; `a252737` error snapshots and single-window
capture. The accepted evidence and documentation are tagged `v0.3.0` on
`codex/advanced-public-app`.
