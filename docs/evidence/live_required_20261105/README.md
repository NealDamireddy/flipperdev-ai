# Live required acceptance — November 5, 2026

Firmware mismatch resolved and both acceptance cases executed on the physical
Flipper, using the standalone installed 0.7.0 wheel from commit `77e2443c`.
The source and acceptance policy were unchanged.

## Firmware

The device previously ran Official 1.5.1-rc (`3c1fa458`). qFlipper-cli 1.3.3
backed up internal storage, then `qFlipper-cli -c release` completed its normal
full update to Official **1.5.1 / 9e810dc3**, target 7, API 88.2, protobuf 0.25.
The same device UID `7B99520127E18000` was confirmed afterward.

The [official update directory](https://update.flipperzero.one/firmware/directory.json)
is archived alongside the official build metadata and update log. Its recorded
SHA-256 for the metadata matches the downloaded bytes. The updater verified all
six update files on the SD card before reboot and reported full-update SUCCESS.
No factory reset or forced recovery was used. Internal backup is retained locally
at `.local/firmware-backups/20261105-required-acceptance/internal-storage.tar`;
private device settings are deliberately excluded from Git. The updater's own
SD update files were left intact.

## Hardware results

| Case | Ordinary tests | Required acceptance | Cleanup / final health |
| --- | --- | --- | --- |
| Positive Counter | PASS, 6 assertions, 18 steps | PASS, all 8 checks | PASS / PASS |
| Deliberately wrong border pixel | FAIL as expected | FAIL at launch readiness | PASS / PASS |

The negative contract expected white at pixel (4,35), while the captured border
was black. Later response and exit checks were NOT_RUN, not falsely marked PASS.
Harness teardown still closed the app, verified its bytes, removed the temporary
FAP, and verified its absence. Both attempts released their connection without
cleanup errors. A separate final probe confirmed the original device remained
on the pinned firmware and its loader was idle.

See `positive-job/attempts/0001/report.json` and
`negative-job/attempts/0001/report.json` for assertions, captures, checks, timing,
cleanup, and artifact hashes. Durable SQLite jobs and summaries are retained;
absolute receipt paths refer to the original checkout and relative artifacts
remain within each archived job. `package.json` identifies the installed wheel
and records byte-for-byte equality with current Python source.

## Repeating the run

From the repository root, with the hardware package installed and the USB port
free, create fresh jobs outside this immutable evidence directory:

```sh
flipper-hw job-create docs/evidence/live_required_20261105/positive.json --job-dir /tmp/counter-positive-new
flipper-hw job-run /tmp/counter-positive-new
flipper-hw job-create docs/evidence/live_required_20261105/negative.json --job-dir /tmp/counter-negative-new
flipper-hw job-run /tmp/counter-negative-new
```

The negative command intentionally exits 1 with FAIL. Its failure demonstrates
that an incorrect app expectation is rejected while cleanup still succeeds.
This establishes the declared Counter behaviors, not exhaustive application
correctness or broad firmware compatibility. No LLM was involved in execution.
