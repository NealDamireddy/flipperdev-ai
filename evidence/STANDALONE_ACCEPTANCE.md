# Standalone verification core — milestone 1

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

Accepted on 2026-11-04. Version 0.4.0 provides a deterministic CLI-driven
verification lifecycle. It is the first stage of the
[independent testing-system roadmap](../docs/ROADMAP.md); autonomous test planning
and unattended job recovery remain later stages.

## Delivered

- `flipper-hw validate SPEC` checks the complete manifest and local inputs without
  invoking a build or claiming USB.
- `flipper-hw verify SPEC --evidence-dir DIR` builds or stages the declared app,
  checks installation/data-path absence, installs with checksum verification,
  runs the inline case, records assertions, and attempts verified teardown under
  one device lease.
- Version 2 cases add saved-byte/hash/size assertions and earlier-screen region
  comparisons, with bounded actions and strict namespace/reference validation.
- Reports distinguish PASS, FAIL, ERROR, and OBSERVATION. The original test
  verdict survives a teardown error; skipped steps are explicit. `summary.md`
  provides a deterministic human-readable report.
- Core logic contains no Coach or Pomodoro behavior. The counter uses generic
  pixels/region checks, while the public app uses the same engine for file and
  screen assertions. Existing standalone scripts and version 1 cases remain
  available for compatibility.

See the [usage/specification guide](../docs/VERIFICATION.md),
[counter case](../hardware/cases/counter.verify.json), and
[Pomodoro case](../hardware/cases/pomodoro.verify.json).

## Independence from the development agent

The actual live commands executed the installed wheel from a fresh virtual
environment and copied fixture workspace under `/tmp`, outside the source
checkout. `PYTHONPATH` and Codex environment variables were removed for the live
child processes. The reviewer also ran all three initial validations with an
empty environment. Imported modules resolved to that virtual environment's
`site-packages`, not the checkout. No model service or agent host is a runtime
dependency. Runtime requirements are pyserial and Pillow; uFBT is a separately
provisioned build tool for source cases.

[Installation receipt](standalone_package/installation.json) and
[wheel](standalone_package/flipper_hardware_harness-0.4.0-py3-none-any.whl):

`7bc16c9ff8984befdb5a3920ea57b2d6d46f6bc50cdd7d0c0bb8aba117a5eca2`

All ten packaged Python modules were independently compared byte-for-byte with
the implementation. The SDK/toolchain was explicitly supplied to source builds;
the executor did not provision or download it. The temporary test installation
is disposable; the wheel, specs, source, and evidence are retained in this repo.

## Hardware acceptance

| Case | Outcome | Evidence |
| --- | --- | --- |
| Source-built counter | PASS, exit 0, six assertions; independent cell oracle confirms 0 → 1 → 1 → 0 after relaunch | [report](standalone_counter/report.json), [summary](standalone_counter/summary.md), [invocation](standalone_package/counter_invocation.json) |
| Public Pomodoro persistence | PASS, exit 0, fourteen assertions; saved/discarded/reopened settings and screen anchors match | [report](standalone_pomodoro_v2/report.json), [summary](standalone_pomodoro_v2/summary.md), [invocation](standalone_package/pomodoro_v2_invocation.json) |
| Deliberate wrong counter pixel | FAIL, exit 1; subsequent checks skipped, owned app closed and removed | [report](standalone_negative/report.json), [summary](standalone_negative/summary.md), [invocation](standalone_package/negative_invocation.json) |

All three acceptance runs verified removal of their temporary FAPs, returned the
loader to idle, and released the serial lease without cleanup errors. Pomodoro
also verified deletion of its four-byte config and empty isolated directory.
Existing installations from prior experiments were outside these declared paths.
Firmware remained clean Official 1.5.1/API 88.2/protobuf 0.25.

The first [Pomodoro spec run](standalone_pomodoro/report.json) returned FAIL with
clean teardown. It captured the timer screen immediately after requesting the
settings view. Both saved-reference and restored captures were the wrong view,
and differed as the timer animated. This was a fixture-timing issue, not evidence
of failed persistence: the saved bytes matched `1a051e01` throughout. The corrected
declarative spec adds settling waits and independent pixels identifying the
settings screen and the 25/26-minute digits before region comparison. It does
not relax the expected file contents or pixel equality. The first spec and
failed evidence remain in its run directory.

## Independent verification

The [independent review](standalone_independent_review.md) checked wheel contents,
out-of-checkout execution, artifact hashes, raw framebuffer decoding, values,
case verdicts, and cleanup. It verified 73 counter artifacts, 109 first-Pomodoro
artifacts, 140 corrected-Pomodoro artifacts, and 38 negative-case artifacts.
The reviewer issued no physical-device commands; the lead alone operated USB.

All **210 offline tests** passed, including 19 separately authored review cases.
Tests cover malformed late input without device access, preexisting paths,
single-lease lifecycle, wrong expected values, cleanup failure with preservation
of the original verdict, declared-path containment, file evidence and screenshot
comparisons, and the earlier transport/error-reporting regressions.

## Boundaries and next milestone

This release executes caller-specified checks. It does not infer arbitrary app
requirements or decide that an entire app is correct. Screen comparisons require
meaningful expected anchors/references. Build inputs are trusted local code;
there is no sandbox for arbitrary downloaded build scripts. No model provider,
credentials, or API billing has been configured.

The connection still uses CLI plus RPC. The earlier intermittent CLI
log-cancellation timeout remains unresolved and is covered in the
[device-backend limits](../docs/DEVICE_BACKEND.md). Cleanup is best effort after
transport loss and does not erase unknown files or changed FAPs. Basic setup
checkpoints are not a durable job/resume implementation.

Next is stage 2: durable jobs, interruption/reconnection recovery, ownership
reconciliation, explicit residual-state handling, and repeatable unattended
regressions. Stage 3 adds the independently runnable agent controller on top of
this executor; it must preserve these evidence and verdict boundaries.

Release branch: `codex/standalone-verification-core`; tag: `v0.4.0`. All records
and the selected wheel are committed locally. No remote push was performed.
