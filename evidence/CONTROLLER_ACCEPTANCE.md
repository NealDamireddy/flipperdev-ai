# Milestone 3: standalone agent controller

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

Version 0.6.0 introduces a persistent objective controller, a replaceable
reasoning-provider interface, and a Codex CLI adapter using the existing
ChatGPT login. It runs independently of the desktop conversation, while
retaining a temporary Codex CLI dependency for reasoning.

The controller freezes a required baseline and explicitly selected source text,
accepts only append-only model extensions, validates the full test, runs a
durable job, and requests evidence-referenced analysis. Model analysis is
advisory and cannot change the deterministic verdict. The job remains bound to
its original proposal, budgets, device, and evidence across resumption.

## Installed-package physical acceptance — 2026-11-04

The tested [wheel](controller_package/flipper_hardware_harness-0.6.0-py3-none-any.whl)
has SHA-256 `6ead237494ecf1e309b073ffd84f1a9ba3d21b0188ae1da6bdc2aad4c50cdf37`.
All 16 Python modules match the reviewed source. A fresh Python 3.12 environment
installed it with pyserial 3.5 and Pillow 13.0.0. Commands ran from a scratch
workspace outside the repository with development-session and API-key variables
removed. Explicit uFBT/SDK paths built the Counter before hardware operations.

The live adapter used Codex CLI 0.147.0, explicit model `gpt-5.6-sol`, strict
configuration, ChatGPT authentication, no tool events, and no API fallback.
Each objective used two model calls—proposal and analysis—within its three-call
budget. Request, response, schema, sanitized events, and usage are retained.

| Objective | Model proposal | Physical result | Model analysis |
| --- | --- | --- | --- |
| Counter two-press extension | 11 extra steps and 3 assertions grounded in the selected C source; baseline unchanged | 29 steps, all 9 assertions PASS; clean uninstall | Correctly reports reset, two filled cells, and idle exit with evidence IDs |
| Deliberate wrong expectation | No extension; baseline unchanged | First assertion FAIL: expected black at (9,40), observed white; 5 later assertions SKIPPED; bounded exit and clean uninstall | Preserves FAIL, explains source/frame mismatch, and identifies later behavior as unverified |

- [Positive result](controller_live/positive-run.json),
  [generated proposal](controller_live/positive/model-001/response.json),
  [physical attempt](controller_live/positive/job/attempts/0001/report.json).
- [Negative result](controller_live/negative-run.json),
  [generated proposal](controller_live/negative/model-001/response.json),
  [physical attempt](controller_live/negative/job/attempts/0001/report.json).
- [Final fresh hardware connection](controller_live/final_check/final.json)
  confirms the loader is idle and the temporary FAP is absent. Neither case uses
  app data files. Firmware remained Official 1.5.1, API 88.2, protobuf 0.25 on
  Flipper UID `7B99520127E18000`.
- Repeating the [positive](controller_live/positive-idempotent.json) and
  [negative](controller_live/negative-idempotent.json) terminal controller
  commands with nonexistent model executable and device paths returned their
  original verdicts and left controller state bytes unchanged.

The independent reviewer decoded all eight Counter cell centers directly from
PNG files: all white after reset, exactly the first two black after two OK
presses. All 135 indexed hardware artifacts matched their hashes and sizes.
Both analyses referenced valid evidence IDs. [Independent report](controller_independent_review.md).

## Offline acceptance

[326 tests passed](controller_offline_tests.txt), including independent real
subprocess SIGKILL tests at proposal, committed-job, upload, and analysis
boundaries. Checks cover immutable baselines, context containment, symlinks and
hidden files, corrupted inputs and reports, durable budgets, concurrent control,
missing/replaced jobs, wrong-device recovery, provider timeouts/output limits,
unexpected tools, model reroutes, and false model claims about failed tests.

The acceptance driver additionally checks completed proposal/analysis phases,
exact terminal verdicts, and a nonempty positive extension. The checks were
strengthened after the reviewer observed that an exit code alone preserves the
hardware verdict even if analysis fails. Retained live receipts satisfy the
stronger checks; hardware was not rerun merely to repeat unchanged assertions.

## Provider compatibility findings

Four initial adapter-only diagnostics were retained in `controller_adapter_smoke`
through `controller_adapter_smoke4`. The CLI first emitted a missing model
metadata warning for `gpt-6.1-sol`, then explicitly rejected that model for this
ChatGPT-authenticated CLI account. Two host-only diagnostic runs narrowly
bypassed the known metadata warning to expose the subsequent provider failure;
these were not acceptance runs and never used hardware.

The adapter now recognizes only that exact requested-model metadata warning,
while retaining fatal unsupported-model/reroute checks. The local catalog listed
`gpt-5.6-sol`; the host disclosed and explicitly selected it for runtime.
[Smoke 5](controller_adapter_smoke5/audit.json) succeeded. Final installed-wheel
runs also used `--strict-config` and produced no warning or tool events.
The development builders remained GPT-6.1 Sol. This discrepancy is a measured
client/account limitation, not a general claim about model availability.

## Limits and follow-on work

A natural-language objective alone is not a test oracle: this version requires
a supplied baseline and selected context. It performs one bounded proposal,
execution and analysis sequence, with explicit recovery/resume. It does not yet
repair source, discover arbitrary app requirements, grade screens with a model,
queue multiple devices, or provide a local/API model backend.

Model requests have time and output limits; hardware/build operations and
steps have separate bounds. There is no global wall-clock or monetary quota
cap. A killed parent can leave a dispatched reasoning turn briefly running,
but the persisted reservation stays spent and that process has no hardware
lease. Tool restrictions depend on the supported CLI honoring configuration;
unexpected event types fail closed rather than authorizing more capabilities.
Trusted local state and exclusive device custody assumptions from milestone 2
remain. No power-loss or USB-unplug recovery claim is added here.
