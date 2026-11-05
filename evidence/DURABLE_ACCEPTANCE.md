# Milestone 2: durable jobs and recovery

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

The standalone Python package adds `job-create`, `job-status`, `job-run`,
`job-recover`, and `job-resume`. Jobs freeze the test specification and FAP,
reserve bounded attempts and recoveries in a SQLite WAL journal, retain every
checkpoint, and bind all subsequent writes to the original Flipper UID.
Recovery checks recorded absence and ownership before cleanup and starts a new
whole attempt rather than replaying an uncertain button press.

## Physical acceptance — 2026-11-04

Hardware: Flipper Zero Risamipl, UID `7B99520127E18000`, Official 1.5.1,
commit `9e810dc3`, API 88.2, protobuf 0.25. No reset, firmware flash, cable
removal, or power interruption occurred during these tests.

| Cut | Observed interruption and reconciliation | Fresh result |
| --- | --- | --- |
| Upload | Own child received SIGKILL after the first real write; last durable checkpoint `install_started`. Recovery read exactly 512 stored bytes, matching the frozen FAP prefix, and removed them by observed hash. | Counter attempt 2 PASS, 6 assertions |
| Running case | SIGKILL at wait entry after Pomodoro saved configuration `1a051e01`; checkpoint `step_started`. Recovery read the same bytes, verified the app, exited with two recorded Back inputs, and removed declared data and app. | Pomodoro attempt 2 PASS, 14 assertions |
| Teardown | SIGKILL after real uninstall verified absence but before its completion checkpoint. The journal retained test verdict PASS while the job remained INTERRUPTED. Recovery observed absence and completed cleanup. | Counter attempt 3 PASS, 6 assertions |

The first teardown attempt was launched prematurely while Pomodoro still owned
the serial lease. It failed `device_busy` before claiming the device; no barrier
was reached and no SIGKILL occurred. This is retained as attempt 1. Journal-only
recovery consumed a recovery slot without USB; teardown interruption was attempt
2 and its fresh successful run was attempt 3. Budgets were not increased.

Evidence:

- [Upload kill](durable_live/partial_upload_fault/kill.json),
  [recovery](durable_live/partial_upload/recoveries/0001/report.json),
  [job history](durable_live/partial_upload/jobsummary.json).
- [Running-case kill](durable_live/case_wait_fault/kill.json),
  [recovery](durable_live/case_wait/recoveries/0001/report.json),
  [job history](durable_live/case_wait/jobsummary.json).
- [Premature busy attempt](durable_live/cleanup_uninstall_fault/kill.json),
  [teardown kill](durable_live/cleanup_uninstall_fault2/kill.json),
  [recovery](durable_live/cleanup_uninstall/recoveries/0002/report.json),
  [job history](durable_live/cleanup_uninstall/jobsummary.json).
- [Final fresh connection](durable_live/final_check/final.json): idle loader,
  all three temporary FAP paths and Pomodoro fixture root absent.

Each fault worker performs a real operation before publishing its marker and
raw traffic snapshot. The parent validates its own child's PID, sends SIGKILL,
and records return code -9. These test-only scripts are separate from the
production package. Interrupted attempts retain their original state and
artifacts; recovery never manufactures a passing verdict for them.

## Standalone and offline acceptance

The retained [0.5.0 wheel](durable_package/flipper_hardware_harness-0.5.0-py3-none-any.whl)
has SHA-256 `7160e2ef631d6c28afd312dfd08883f01e2fb4cd404b9522858e78eb3b611be6`.
All 13 packaged Python modules matched the reviewed source. It was installed into
a fresh temporary Python 3.12 environment with pyserial 3.5 and Pillow 13.0.0.
All live commands ran from outside the repository with Codex environment and
API-key variables removed. The final receipt records the installed module path,
version, working directory, and absence of those environment variables.
Counter jobs built with explicitly provisioned local uFBT before USB use;
Pomodoro used its pinned public-app artifact. All jobs then used frozen copies.

278 offline tests passed, including 25 independent checks. They cover real
subprocess termination, stale versus live leases, interruption before mutation,
frozen inputs, retained FAIL/PASS verdicts, device substitution, changed/empty
remote bytes, foreign loader state, unknown files, journal failure, and durable
Back/attempt/recovery limits. [Independent report](durable_independent_review.md).

## Scope and limits

The local job directory and filesystem are trusted, and device ownership assumes
exclusive custody of the declared targets during downtime. The pinned firmware
reports a loader display name, not a cryptographically attributable running app
path; launch intent, exact artifact bytes, and custody together support recovery.
Unknown or empty contents require operator attention rather than speculative
deletion. Process-kill acceptance does not prove power-loss or USB-unplug behavior.
The earlier intermittent log-cancellation timeout remains undiagnosed.

This milestone supplies durable execution for a future independent agent
controller. It does not yet provide that controller, a multi-job scheduler,
a model integration, arbitrary-source build isolation, or fleet CI.
