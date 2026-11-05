# Coach Watch hardware experiment — 2026-11-04

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

**Outcome:** the harness built and deployed a pinned public application, reproduced
its failed-save data loss on physical hardware, and verified a local repair. This
is a bounded persistence regression, not certification of the whole application.

Source: [alaviation/flipper-coach-watch at e6900dd](https://github.com/alaviation/flipper-coach-watch/tree/e6900dd01750b88dd7544d636e22f47b9081f89e),
MIT, Copyright 2026 iz1poz. The [preserved source and adaptations](../hardware/experiments/coach_watch/README.md)
include original files, license, SHA-256 manifest, baseline instrumentation diff,
repair diff, staged-source manifests, compiler logs, and FAPs. Tested baseline
means the public source with documented logging and isolated app/storage names.

The actual Flipper ran clean Official 1.5.1 (`9e810dc3`), API 88.2, protobuf 0.25.
All four selected FAPs were built with the pinned matching official SDK, uploaded
through the Python harness, and verified by remote MD5 before launch. Each receipt
also identifies the host artifact by SHA-256. No firmware change was made.

| Run | Result | Automated checks | Evidence |
| --- | --- | ---: | --- |
| Baseline, normal save | Save/reset, exit, reopen history and readback correct | 9 | [report](coach_baseline_normal_v2/report.json) |
| Baseline, blocked save | Reset discarded elapsed time/split; Back exited without saving | 9 reproduction checks | [report](coach_baseline_failure/report.json) |
| Repaired, blocked save then recovery | Failed Reset/Back retained state; same instance saved after blocker removal | 15 | [report](coach_repaired_failure/report.json) |
| Repaired, normal save | Save/reset, exit, reopen history and readback correct | 10 | [report](coach_repaired_normal/report.json) |

The 43 automated checks are supplemented by the [independent source, artifact, and
visual review](coach_independent_review.md). Raw reports retain their original
pending-visual-review status; the separate review records that acceptance. A
baseline reproduction check passing means the bug was observed, not that original
behavior met the desired requirement.

## What the hardware showed

A regular file containing a known sentinel at the isolated failure save-directory
path blocked session creation. The original app's failed Reset changed a paused
00:03.21 session with one 00:02.34 split into the exact initial 00:00.00 screen.
A second session was lost on Back: the loader became idle while the verified
sentinel still blocked saving. The original app data directory was not touched.

The repaired app retained 00:03.22 and the 00:02.34 split after both failed Reset
and Back, kept its unsaved marker, and displayed **Save failed**. The timer/split
framebuffer region remained byte-identical. The loader confirmed the app stayed
running. After SHA-256-checked removal of the sentinel, Right saved from the same
paused instance. Readback of `20261104_160635.txt` matched the screen, exit did not
create another file, and relaunch displayed the matching history entry and detail.

The repair preserves pending state when saving fails, checks write counts and close
results, and exclusively creates timestamped files to avoid overwriting a previous
same-second session. Native tests exercise failed open, short write, failed close,
timestamp collision, cleanup failure, and retry. Independent mutation checks
confirmed the tests reject five regressions. The final offline suite passed all
112 tests.

## Log notes and harness finding

CLI debug windows captured `CoachVerify` running heartbeats, for example
`running ms=853 splits=0` then `running ms=1855 splits=0` during the repaired fault
case. These confirm execution during the capture window. RPC gestures and CLI
logging share a connection and run in separate phases, so these captures do not
include every save-event log. Save outcomes are established with raw screenshots,
loader state, and byte-for-byte session reads.

The [first normal run](coach_baseline_normal/report.json) ended with an assertion
error: its initial directory entry omitted size (decoded as zero), while the next
stat/read returned the complete 69-byte file; later enumeration reported 69. Raw
serial replies confirm this originated on the device. The exact reason is not
established. The final harness checks names/types for directory membership and
actual file bytes for persistence. The failed run remains intact.

## Reuse and limits

The [host experiment script](../hardware/scripts/coach_watch_hardware.py) accepts a revision,
namespace, matching FAP, and fresh evidence directory. It uses the Python Device
API for all I/O and records raw traffic, receipts, logs, screenshots, session
readbacks, assertions, and cleanup. The final failure and repaired runs also
include an executed-script snapshot. The earlier normal runs precede that addition.

The failure pair requires an absent failure namespace for the baseline and its
matching sentinel for the repaired run. After successful recovery that path is a
directory containing the saved session; rerunning the baseline intentionally
refuses to overwrite it. Provision a separately reviewed fresh namespace for a new
fault campaign. Do not erase evidence data merely to repeat the script.

Short-write and close failures were injected in native tests, not forced on the
physical SD card. Power interruption or failed cleanup can leave a partial file;
unsaved RAM does not survive power loss. The upstream GUI concurrency model remains.
The app's history limit and unrelated functions were not exhaustively tested.

Final device state: loader idle and USB lease released, with no cleanup errors in
the four accepted runs. Four scoped test apps and their isolated saved sessions
remain on the SD card. The blocking sentinel was removed. Source changes and
evidence are local to the standalone harness repository; no upstream PR or remote
push was performed.

## Post-experiment cleanup

After the user returned the device from NFC to its home screen, the
[cleanup run](coach_cleanup_completed/report.json) verified the installed SHA-256
and removed both baseline Coach apps and the repaired failure-test variant.
All three paths were verified absent. The repaired normal Coach app and saved
session data were retained. The loader was idle and there were no cleanup errors.
Six superseded local builds were removed from the working tree; tag `v0.2.0`
retains them. The four selected regression builds and original evidence remain.
