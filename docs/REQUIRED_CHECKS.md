# Required application acceptance checks

The hardware framework separates ordinary test assertions from application
acceptance. A verification specification with version 2 selects the fixed
`interactive_app_v1` policy and supplies an app behavior contract. Version 1
remains compatible and does not claim this acceptance policy was satisfied.

The policy requires eight checks:

| Check | Required evidence |
| --- | --- |
| Device readiness | Eligible device identity/firmware, exclusive session and idle loader before mutation. |
| Artifact compatibility | Valid FAP manifest with the supported hardware target and API profile. |
| Installation integrity | Installation receipt matching the frozen app and verified remote bytes/checksum. |
| Launch readiness | Owned launch followed by an expected app observation within its declared deadline. |
| Responsiveness | A bound input between before/after observations with asserted observable change. |
| Controlled exit | An explicit owned exit action followed by an observed idle loader within its deadline. |
| Cleanup | Declared temporary app/data removed with verified absence, and no cleanup/release errors. |
| Final device health | The original eligible device responds and reports an idle loader after teardown. |

The agent may propose additional checks. It cannot remove the required policy,
change its version, alter the baseline contract or expected values, or supply its
own passing receipts. Optional capability declarations remain additional coverage
and do not replace mandatory application acceptance.

## App behavior contract

The contract binds checks to existing step IDs and zero-based assertion indices.
It does not create hidden button presses or assume that every app has the same
UI. A Counter example names its launch, initial screenshot, increment input,
changed screenshot, exit input, and idle-loader query. Those steps and their
assertions still execute through the ordinary runner.

Readiness and responsiveness need app observations, not a `help` or memory query.
Input delivery alone does not prove app responsiveness. The response contract
must describe an expected observable change; unsupported behavior needs a future
policy rather than a made-up success. A static screen may be correct for an app,
but that screen alone cannot satisfy the response requirement.

Use [the Counter acceptance specification](../hardware/cases/counter.required.verify.json)
as a runnable example and [the negative specification](../hardware/cases/counter-negative.required.verify.json)
to exercise a deliberately incorrect baseline assertion.

## Meaning and limits

The policy checks particular observed behavior; it does not prove that an app can
never crash, leak memory, or mishandle any input. Matching a display name and app
hash relies on the existing exclusive-custody assumption. Observed state changes
support the declared behavior but are not proof of causality for arbitrary apps.

Deadlines apply to the recorded interval between bound operations. Device I/O
has its own timeout; these deadlines do not create a global real-time scheduler.
A required check that was skipped or lacks evidence cannot pass. Cleanup or
transport release errors prevent acceptance even when behavioral assertions pass.
An interrupted attempt cannot gain acceptance merely because recovery cleaned it.

Keep source builds trusted, retain the complete job evidence, and use the pinned
Official firmware/SDK profile. Other firmware targets, headless apps, background
services, arbitrary UI interpretation, and additional capability policies need
separate definitions and acceptance fixtures.

## Running and reading results

From `hardware/`, use `flipper-hw policies` to inspect the fixed policy and
`flipper-hw validate cases/counter.required.verify.json` for offline contract
validation. Run it with the existing `verify` or durable `job-create` / `job-run`
commands and a pinned uFBT SDK, or replace the app project with a trusted FAP
`artifact` path and its `sha256`. Installation and cleanup remain harness-owned.

The report's `acceptance` object contains `policy`, `verdict`, and a complete
`checks` table with status and evidence for every required check. Per-check
statuses are `PASS`, `FAIL`, `ERROR`, or `NOT_RUN`. Overall acceptance is `PASS`,
`FAIL`, `ERROR`, or `INCOMPLETE`; legacy plans use `NOT_REQUESTED`. The ordinary
`test_verdict` remains separate. Durable job and controller views carry the
acceptance result; model analysis cannot upgrade it.

The v1 interactive policy conservatively accepts only target 7 / API 88.2 FAP
metadata against the pinned Official firmware profile. This is narrower than
the firmware loader's general compatibility rules. Contract launch through
exit must describe one app instance; further relaunch tests may follow its
controlled exit. Extra mutating actions cannot stand in for the bound response.
