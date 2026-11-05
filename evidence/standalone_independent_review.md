# Standalone verification independent review

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

## Scope

This review covers the manifest entry point, the device lease and ownership guards, the case verdict and cleanup receipts, and the offline evidence path. The reviewer issued no physical device commands.

The pre-change offline suite passed 153 tests. The existing fake wire tests independently check that FAP uninstall reads and hashes a bounded regular file, requires an idle loader, deletes nonrecursively, and verifies absence. They also check that fixture directory removal rejects nonempty directories and verifies absence after a nonrecursive delete.

## Ownership boundaries

A harness-prefixed name is a namespace restriction. Ownership for a specific run also requires an absence check under the lease before any install or app action. The pinned RPC write uses create-always semantics, so the lease excludes competing harness sessions while the operator must exclude concurrent device-side writers. The app and build inputs are executable code and need to be trusted to confine their own side effects to the declared fixture roots. The wrapper can validate its inputs and limit its own commands.

Filesystem aliases matter for duplicate paths and cleanup ordering. FAT accepts case aliases. The local evidence filesystem can also be case-insensitive, so screenshot IDs that differ only in case may map to the same evidence file.

The existing external-app close primitive can send one Back gesture when firmware requires manual closure. The device context also attempts closure on release when it still tracks an owned app. These paths need to be included when describing what the manifest's Back limit controls.

## Offline results

Nineteen independent checks passed. The full offline suite passed 210 tests in the same snapshot, and `git diff --check` exited successfully. The three shipped verification specs also passed the local CLI validator.

- Invalid digest, foreign cleanup path, invalid Back limit, duplicate case-insensitive cleanup paths, and a late shell action all failed without invoking a build or constructing a device. A valid project validated without either dependency.
- A preexisting FAP, a preexisting fixture root, and an occupied loader each stopped the run before installation. The fakes retained the original state.
- Fake cases exercised PASS, FAIL, ERROR, and OBSERVATION with one lease across setup, case, and cleanup. A failing directory cleanup still allowed hash-checked uninstall, and the overall ERROR retained the underlying test verdict or case I/O error.
- A zero Back budget left the owned app running and blocked filesystem cleanup. A one-gesture budget returned the fake loader to idle before cleanup. Both paths released the fake lease.
- V2 rejected a forward screenshot reference before opening a device. The SHA-256 assertion rehashed the fresh captured bytes and detected a mismatch despite matching receipt metadata. Reused evidence from the probe produced ERROR.
- The standalone wrapper verifies the exact installed FAP before launch, normal button input, or teardown Back and rechecks loader ownership before input. The explicit close routine disarms the generic device context fallback so it cannot spend a second Back budget.

## Wheel inspection

All 10 packaged Python modules in the inspected 0.4.0 wheel matched the workspace source bytes. Its console script points to `flipper_hardware.cli:main`. Its base requirements are pyserial and Pillow, with pytest and uFBT confined to optional extras. This confirms the package manifest has no model or Codex dependency.

The wheel used by the installation receipt hashed to `7bc16c9ff8984befdb5a3920ea57b2d6d46f6bc50cdd7d0c0bb8aba117a5eca2`. I reran all three `validate` commands through the installed `flipper-hw` entry point from the scratch workspace with an empty environment. Each returned exit code 0 and JSON status OK with empty stderr. [Installation receipt](standalone_package/installation.json)

## Live receipts

### Source-built Counter

All 73 indexed artifacts matched their recorded sizes and SHA-256 digests. The archived build artifact and staged install FAP were byte-identical, and the hash-checked uninstall readback matched them. The source manifest digest matched the build receipt. I reconstructed the four PNG captures from the raw 1,024-byte framebuffers and checked every pixel. An independent eight-cell check found counts 0, 1, 1, and 0 after launch, increment, unrelated key, and relaunch. The run recorded six passed assertions, confirmed the FAP absent after uninstall, and released the lease with no cleanup errors. [Counter report](standalone_counter/report.json)

### Intentional Counter failure

All 38 indexed artifacts matched their hashes and sizes. The framebuffer and PNG agreed, with the first cell's center white at (9, 40) where the negative specification expected black. The installed entry point returned exit code 1, recorded FAIL, and skipped the remaining case steps. Cleanup used one Back gesture, confirmed the idle loader, then verified absence after removing the byte-matched FAP. The lease released with no cleanup errors. [Negative Counter report](standalone_negative/report.json)

### Pomodoro first attempt

All 109 indexed artifacts and five raw framebuffer-to-PNG conversions matched. The saved and after-discard configuration bytes were both `1a051e01`. The equality check failed because the supposed reference and restored settings captures both showed the timer screen at different frames. The two captures differed at 827 pixels. Relaunch was skipped. Cleanup verified the declared file, empty directory, fixture root, and FAP absent, and released the lease with no cleanup errors. The first attempt exposed a case timing and screen-identification gap before acceptance of the settings lifecycle. [First Pomodoro report](standalone_pomodoro/report.json)

### Pomodoro corrected case

The updated specification waits for the menu transition and identifies the settings screen with fixed pixels before comparing captures. All 140 indexed artifacts matched their recorded sizes and digests. Each of the six PNGs matched its raw framebuffer pixel for pixel. The saved, restored, and relaunched settings captures match byte for byte, with all three independently checked settings anchors present. The unsaved edit differs from the saved capture. The saved, after-discard, and after-relaunch readbacks contain the same four bytes, `1a051e01`.

The installed entry point returned exit code 0 and all 14 assertions passed. The idle loader was confirmed before cleanup. I compared the file cleanup readback to the saved bytes and the FAP readback byte for byte to both the staged input and the pinned artifact. The file, empty directory, fixture root, and FAP all have absence receipts. The lease released with no cleanup errors. [Corrected Pomodoro report](standalone_pomodoro_v2/report.json)
