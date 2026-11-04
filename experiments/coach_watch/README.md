# Coach Watch storage experiment

This experiment uses the MIT-licensed Coach Watch revision
[`e6900dd01750b88dd7544d636e22f47b9081f89e`](https://github.com/alaviation/flipper-coach-watch/tree/e6900dd01750b88dd7544d636e22f47b9081f89e).
[`upstream/`](upstream/) is the full tracked tree exported from that revision, including
the [MIT license](upstream/LICENSE) and upstream images. [`upstream.sha256`](upstream.sha256)
records the exported file hashes. Upstream author credit remains in the application manifest.

[`baseline-adaptation.diff`](baseline-adaptation.diff) records the instrumented baseline
and its two staging substitutions. The baseline retains the original save, reset, and
exit behavior. The `CoachVerify` firmware log tag reports state on relevant button
events and around save attempts. Both instrumented revisions emit a debug-level
elapsed time and split count at most once per second while the timer page is running.
A CLI debug log window can capture these periodic samples between RPC gestures.
RPC use leaves gaps in CLI log coverage. The baseline's `save-ok` means its original
open-based success criterion was met. In both revisions, `run=0` means idle,
`run=1` running, and `run=2` stopped.

[`repair.diff`](repair.diff) records the changes to the baseline. A failed save keeps
the pending timer and splits in memory and shows **Save failed** on the timer page.
Back can retry the save and exits after success. Reset clears the timer after saving
successfully. A running session under the original 50 ms recording threshold can exit
immediately.

The repair creates the timestamped session file exclusively, checks the write byte
counts and close status, and removes an incomplete file when possible. An existing
timestamp causes a retryable save error and preserves the earlier session. File and
directory open attempts are paired with the appropriate close even when opening
fails, as required by the SDK. An interruption or cleanup error can leave a partial
file on disk. The app keeps the unsaved session in memory on reported storage errors.
The upstream GUI thread model remains in place.

| Revision | Namespace | Application ID | Launcher title |
| --- | --- | --- | --- |
| Baseline | normal | `hw_verify_coach_base` | Coach Verify Base |
| Baseline | failure | `hw_verify_coach_base_fail` | Coach Verify Base Fail |
| Repaired | normal | `hw_verify_coach_fixed` | Coach Verify Fixed |
| Repaired | failure | `hw_verify_coach_fixed_fail` | Coach Verify Fixed Fail |

The namespace determines the save path under `/ext/apps_data/`. The normal variant
uses the `hw_verify_coach_normal` directory. The failure variant uses
`hw_verify_coach_failure`, where an experiment-owned regular file at that exact
path prevents creating a session file beneath it. Removing the blocker allows the
app to create the directory on retry. Each revision uses the same path for a
given namespace.

## Build and check

From the harness repository root with the local [official 1.5.1 SDK](../../evidence/official_sdk_pin.json)
and toolchain provisioned as described in the [harness README](../../README.md):

```sh
for revision in baseline repaired; do
  for namespace in normal failure; do
    project=$(.venv/bin/python experiments/coach_watch/stage.py "$revision" "$namespace")
    build_suffix=heartbeat
    if [ "$revision" = repaired ]; then build_suffix=final; fi
    .venv/bin/flipper-hw build --project "$project" \
      --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt \
      --evidence-dir "experiments/coach_watch/builds/${revision}_${namespace}_${build_suffix}"
  done
done
.venv/bin/pytest -q tests/test_coach_repair.py
```

[`builds/`](builds/) records compile receipts, compiler output, and each staged source
manifest. Use `baseline_*_heartbeat` and `repaired_*_final` for the current
builds. Six superseded builds were removed from the working tree after acceptance;
they remain recoverable from Git tag `v0.2.0`. The harness reports
these builds as `BUILT` with hardware verification `not_run`. The host
regression test compiles the repaired handlers against a deterministic storage
double for failed open, short write, failed close, timestamp collision, failed
cleanup, and successful retry.

## Device cleanup

Return the Flipper to its home screen, then run:

```sh
PYTHONPATH=src .venv/bin/python scripts/cleanup_coach_apps.py \
  --evidence-dir evidence/coach_cleanup_new
```

This removes the two baseline apps and the repaired failure-test app only after
their installed bytes match the selected build receipts. It retains the repaired
normal app and saved sessions. Cleanup refuses a busy loader or changed binary,
does not recursively delete data, and records verified absence. It is an explicit
post-experiment step, not automatic cleanup on every exception: a failed run may
contain unsaved state that is needed for diagnosis. The baseline source remains
as an intentional regression fixture; failed-run evidence remains for audit.
