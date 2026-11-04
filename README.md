# Flipper hardware harness

Standalone Python tools for observing a Flipper Zero over USB, building and
installing a test app, and checking device behavior with explicit assertions.
The harness runs locally and needs no model service or API key.

Version 0.4 adds a standalone `validate` / `verify` workflow driven by a JSON
specification. It can build or stage an app, verify installation, execute tests,
write `report.json` and `summary.md`, and verify cleanup. It runs from a normal
terminal without Codex or a model service. See the [verification guide](docs/VERIFICATION.md)
and [staged roadmap](docs/ROADMAP.md) toward an independent agent controller.

Public-app evaluations include
[Coach Watch](evidence/COACH_WATCH_ACCEPTANCE.md) and the more complex
[Flipp Pomodoro campaign](evidence/POMODORO_ACCEPTANCE.md). Each preserves pinned
source, build artifacts, logs, screenshots, and independent review. The Pomodoro
report also documents an unresolved intermittent CLI log-cancellation timeout.

```sh
.venv/bin/flipper-hw validate cases/counter.verify.json
.venv/bin/flipper-hw verify cases/counter.verify.json \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt \
  --evidence-dir evidence/my_counter_verification
```

Use a fresh evidence directory, close other USB clients, and leave the device on
its home screen. Verification refuses existing target apps or fixture namespaces.
The current profile is clean Official 1.5.1/API 88.2. uFBT and its matching SDK must
be provisioned separately for source builds; the verifier does not download them.

## Setup

Use Python 3.11 or later in this repository.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest
```

With uv, install the locked environment using
`uv sync --frozen --extra test --extra build` and run tests with
`uv run --frozen --extra test --extra build pytest`.

The test suite and CI use fake transports and synthetic screen captures. Live
checks are separate and require an attached device on a local or self-hosted
runner. Close qFlipper, Flipper Lab and other serial clients before claiming a
device. If multiple devices are present, select a port from discovery with
`--port`. Device operations use a lease and release it after completion.

## Durable verification jobs

Version 0.5 adds jobs that keep frozen inputs and an attempt journal across
process interruptions. Create a job without claiming USB, then run it when the
device is available.

```sh
flipper-hw job-create cases/counter.verify.json --job-dir .local/counter-job \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt
flipper-hw job-status .local/counter-job
flipper-hw job-run .local/counter-job
```

After an interrupted or errored attempt, use `job-recover` to check and clean up
the prior attempt, then `job-run` to run the full case again if eligible.
`job-resume` combines those two steps. See the [durable jobs guide](docs/JOBS.md)
for device binding, budgets, states, and the interruption evidence.

## Read-only device operations

```sh
flipper-hw discover
flipper-hw probe --evidence-dir evidence/my-probe
flipper-hw command free --evidence-dir evidence/my-memory
flipper-hw logs --seconds 3 --level info --evidence-dir evidence/my-logs
flipper-hw screenshot --evidence-dir evidence/my-screen
```

Use a new or empty evidence directory for every command. Operations return JSON
on stdout and write an operation receipt with timestamps, raw artifacts and
SHA-256 hashes. `python -m flipper_hardware` exposes the same commands.
See [CLI and protocol reference](docs/CLI_REFERENCE.md) for the firmware pins,
observed differences and command behavior.

Log capture uses the device CLI. Screenshots, button gestures and binary
installation use RPC. A CLI log stream ends before any RPC transition, so
events during a screenshot or button gesture may fall in a log capture gap.
The device session receipts identify mode transitions and gaps.

## Build and install the counter app

Install the optional uFBT wrapper with `python -m pip install -e '.[test,build]'`.
Provision an SDK and toolchain explicitly before building. The SDK directory is
the uFBT home containing `current/` and `toolchain/` for your platform. Pick
an SDK matching the device's firmware API. Use a trusted local uFBT executable,
SDK, toolchain and application project. The wrapper supports macOS and Linux.
The [Official 1.5.1 SDK pin](evidence/official_sdk_pin.json) records the SDK
archive URL, SHA-256 and API used for the included fixture. To provision a
verified local SDK archive, run `ufbt-bootstrap --ufbt-home "$PWD/.local/ufbt"
update --hw-target f7 --local /path/to/sdk.zip` and provision the matching
uFBT toolchain under `.local/ufbt/toolchain/` before using the harness build.

```sh
flipper-hw build --project examples/counter_app \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt \
  --evidence-dir evidence/my-counter-build

flipper-hw install evidence/my-counter-build/hw_verify_counter.fap \
  /ext/apps/Tools/hw_verify_counter.fap --evidence-dir evidence/my-counter-install

flipper-hw run-case examples/cases/counter.json --evidence-dir evidence/my-counter-run
```

The build wrapper compiles in a temporary source snapshot with a fresh build
state. It requires an already provisioned SDK and toolchain and bypasses the
uFBT toolchain downloader. Its receipt records the source snapshot manifest,
SDK metadata and API manifest hashes, compiler hash and log, and generated FAP hash. A
`BUILT` result is a compile result with hardware verification `not_run`.
Installation uses project-owned paths and records device-side content
verification. A successful installation establishes which bytes were written.
A launch receipt identifies the device-side FAP by its MD5. Cases can use an
install step before launch to verify in the same session that the bytes match.
The counter case verifies visible behavior after launch, including individual
OK increments, an ignored Up gesture, saturation, and reset after Back and
relaunch.

A direct `launch` is scoped to a single device session. Use a case to keep
the lease across launch, input, assertions and cleanup.

## Cases and verdicts

A case is a versioned JSON object with a name, ordered steps and assertions.
Each step has an `id`, an `action` and an `args` object. Each assertion has
a `step` ID, a `check` and an `expected` value. The whole case validates
before any device is claimed.

| Action | Arguments |
|---|---|
| `probe`, `screenshot`, `close_app` | Empty object |
| `command` | `name`, one of `help`, `info`, `info device`, `device_info`, `free`, `free_blocks`, `loader_info`, `loader info` |
| `logs` | `seconds` (0.1–30), `level` (`default`, `error`, `warn`, `info`, `debug`, `trace`) |
| `press` | `key` (`up`, `down`, `left`, `right`, `ok`, `back`), `kind` (`short`, `long`) |
| `install` | `local` FAP path relative to the case file or absolute, `remote` project-owned FAP path |
| `launch` | `remote` project-owned FAP path |
| `wait` | `seconds` (0–3) |

Use `output_contains` or `output_equals` with a textual expected value.
Use `pixels` with a list of points such as
`{"x": 5, "y": 20, "value": 0}` (0 black, 255 white).
The fixture-specific `counter_count` checks the contrast and geometry of all
eight cells using pixels from the associated PNG. The independent test suite
also checks the fixture geometry with a separate oracle.

The case stops after a failed assertion or action. Its `report.json` retains
the original case SHA-256, observed device identity, completed and failed
steps, evaluated assertions, session events, cleanup state and artifact hashes.
Use exit codes to distinguish results.

| Code | Result |
|---|---|
| 0 | Successful individual operation, build, or case with passing assertions |
| 1 | Case assertion failed |
| 2 | Validation, device, build, or cleanup error |
| 3 | Observation-only case, verification `not_run` |

The [diagnostic case](examples/cases/diagnostic.json) deliberately has no
assertions. Use the [counter case](examples/cases/counter.json) for a test
verdict. Offline fixtures and live receipts are separate evidence.

## Recorded hardware run

The counter case passed 14 assertions across 42 steps on a Flipper Zero
running Official 1.5.1. The report includes the screenshots, raw evidence
hashes and successful lease release. [Counter run report](evidence/live_counter_v1/report.json)

The wrapper build produced the FAP used for the verified install. The earlier
install attempts recorded an RPC status error and a timeout. Their receipts
remain alongside the successful install.
[Build receipt](evidence/live_wrapper_build_v1/build.json) ·
[Verified install](evidence/live_install_v3/operation.json) ·
[First attempt](evidence/live_install_v1/operation.json) ·
[Second attempt](evidence/live_install_v2/operation.json)

## Standalone agent controller

Milestone 3 adds a terminal controller that freezes a required baseline and
selected source context, asks Codex CLI for additional checks, executes a durable
hardware job, and analyzes the evidence. Baseline assertions remain unchanged;
model analysis cannot override the deterministic verdict. The reasoning provider
is replaceable and temporarily uses the existing ChatGPT login through Codex CLI.

```sh
flipper-hw controller-create controller-counter.objective.json \
  --controller-dir .local/counter-controller \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt
flipper-hw controller-run .local/counter-controller --model gpt-5.6-sol
flipper-hw controller-status .local/counter-controller
```

See [controller usage and provider replacement](docs/CONTROLLER.md),
[implementation plan](docs/CONTROLLER_PLAN.md), and
[milestone acceptance](evidence/CONTROLLER_ACCEPTANCE.md).
