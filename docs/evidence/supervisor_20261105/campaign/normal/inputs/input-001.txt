# Flipp Pomodoro hardware experiment

Flipp Pomodoro adds three GUI scenes, an animated countdown, asynchronous phase
completion and notifications, and persistent settings to the harness's prior
stopwatch coverage. The test uses the Flipper's screen, buttons, clock, and SD
card.

The [upstream application](https://github.com/Th3Un1q3/flipp_pomodoro/tree/f274d47cde1d376207d36039ff9111afc1c65330)
is pinned at `f274d47cde1d376207d36039ff9111afc1c65330`. The snapshot contains
its app directory, README, and [MIT license](upstream/LICENSE.md).
[upstream.sha256](upstream.sha256) lists all 42 snapshot files.
The [isolation patch](isolation.diff) changes the app identity, its generated
icon header includes, and the settings directory. It suppresses Dolphin deeds
on launch and focus completion to avoid updating the device's global pet state.
The completion log describes the focus completion event and the app still counts
completed focus phases in its own statistics.

## Build

From the hardware project root, with the official 1.5.1 uFBT SDK and
toolchain already provisioned:

```sh
project=$(.venv/bin/python experiments/flipp_pomodoro/stage.py)
.venv/bin/flipper-hw build --project "$project" \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt \
  --evidence-dir experiments/flipp_pomodoro/.local/rebuild
```

The [selected build receipt](builds/official_1_5_1_final/build.json) records the
SDK, compiler, source manifest, and FAP hash. The [compiler log](builds/official_1_5_1_final/build.log)
shows the final check for hardware target 7 and API 88.2. The resulting loader
title is `Pomodoro Verify` and the app ID is `hw_verify_pomodoro`. A second
build produced the same source manifest. Its FAP differed only in the four-byte
`.gnu_debuglink` checksum. Use the selected FAP's receipt to verify installed bytes.

## Device inputs and files

Run the complete host campaign from the hardware project root with a fresh evidence
directory and the device on its home screen:

```sh
PYTHONPATH=src .venv/bin/python scripts/pomodoro_hardware.py \
  --evidence-dir evidence/pomodoro_next_run
```

The campaign requires both its app path and data directory to be absent. It
checks settings save/discard/relaunch, real-time completion and statistics,
five repeat launches with scene roundtrips, legacy settings migration, and
truncated-file fallback. It then removes the checksum-matched config, empty
directory, and installed app. Evidence stays on the host. Screenshots require
independent visual review; heap readings are observations, not a leak guarantee.

If a connection failure interrupts teardown, a fresh connection can use the
previous run's verified installation and namespace ownership evidence:

```sh
PYTHONPATH=src .venv/bin/python scripts/cleanup_pomodoro.py \
  --from-report evidence/pomodoro_next_run/report.json \
  --evidence-dir evidence/pomodoro_next_recovery
```

Recovery refuses a changed app binary, unrelated running app, or unexpected
files. It saves the bytes it removes and verifies absence; it does not flash or
reset the device.

- Install the selected build at `/ext/apps/Tools/hw_verify_pomodoro.fap`.
- The app creates only the settings file
  `/ext/apps_data/hw_verify_pomodoro/pomodoro_timer.conf` and its containing
  directory. Check the paths are free before use. Remove the exact installed
  FAP and test-owned settings file, then remove the settings directory if empty.
- Launch into the active timer. Left opens settings. Up and Down select a row.
  Left and Right change the selected value. OK saves and returns to the timer.
  Back returns to the timer and discards edits. The timer adjusts for time spent
  in settings if the saved values are unchanged.
- On the timer, Right advances to the next phase. During an active phase, this is
  a skip. A real Focus completion increments the session counter. Back opens
  Statistics. From Statistics, Left toggles About, Right returns to the timer,
  and Back exits.
- Fresh defaults are 25 minutes Focus, 5 minutes Short Break, 30 minutes Long
  Break, and Once. The test settings 1, 2, 3, and Slide serialize to
  `01 02 03 00`. At one minute, Slide advances to Short Break automatically
  and the app emits `Focus stage completed`. Capture the new phase and the
  Statistics count. Reopening Settings after relaunch checks persistence.
