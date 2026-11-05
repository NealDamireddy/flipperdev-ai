# FlipperDev AI

Flipper Zero application development on pinned **Momentum firmware**: a source-aware retrieval system, a compiler-backed coding harness, and verified-data/fine-tuning experiments.

The [local agent workbench](docs/AGENT_BUILD_WORKFLOW.md) exposes project scaffolding,
SDK lookup, guarded edits, compilation and evidence handoffs to any assistant through
`python -m flipperdev.harness.workbench`. It makes no model/API calls; a local tuned
model can use it independently, with frontier assistance optional. Compilation and
static checks are reported separately from untested runtime/device behavior.

## Which document to open

| When you need… | Open… | Use it for… |
| --- | --- | --- |
| Your next task and its pass condition | [Build workflow](BUILD_WORKFLOW.md) | The short five-step path and commands |
| The purpose and current status of each milestone | [Training and fine-tuning master plan](TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map-october-28-2026) | Decisions, architecture, and later experiments |
| The full gate checklist | [Implementation plan §5](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) | Creating focused tickets and closing milestones |
| Evidence behind the Milestone 2 corrections | [Dated review](MILESTONE_2_REVIEW.md) and [benchmark JSON](MILESTONE_2_BENCHMARK_REVIEW.json) | Reproductions and the original review baseline; recheck against current code |
| The exact firmware/SDK versions | [Firmware pin](configs/firmware_pin.yaml) | Reproducible corpus, builds, and evaluations |
| Current tuned-model RAG results and remaining failures | [V1/v2 comparison](evidence/four_pillars_20261030_scaffold_v2/comparison_v1_v2.json) | Eight paired diagnostic tasks, staged compiler checks, and cost receipts |

The plans formerly assigned different work to “Milestone 2.” The master plan now defines it as **firmware knowledge and RAG**; verified dataset generation is Milestone 5. Development agents may work in parallel; the initial product harness remains a single agent.

## Current build stage (see the master plan for updates)

| Milestone | Status |
| --- | --- |
| 1. Pinned corpus and uFBT foundation | Complete |
| 2. RAG and retrieval benchmark | Complete; `make gate-2` verified at `0e01c93` (16/16 tests pass) |
| 3. Baseline coding harness | Implemented; 8 harness tests pass (`make gate-3`) |
| 4. Held-out base-model coding benchmark | Historical A/B scorecard exists; trace mismatches and failed runs prevent effectiveness conclusions |
| 5. Verified data | Pilot checks complete; resumable native-Luna production dataset in progress |
| 6. First fine-tuned model comparison | One-epoch managed LoRA checkpoint evaluated on eight diagnostic tasks; full base/RAG/adapter/adapter-plus-RAG ablation remains pending |
| 7–8. Scaling, optional ablation, optional inference-agent expansion | Dataset scaling in progress; further training, ablation, and inference-agent expansion remain pending |

Implementation and demonstration builds do not establish model quality. Milestone 4 targets the unmodified model on the same held-out coding tasks **without RAG (A)** and **with corrected RAG (B)**. The current-checkpoint diagnostics below do not complete that base-model comparison.

The [synthetic pilot](data/synthetic_pilot_v1/README.md) contains 12 train, 3 validation, and 3 test rows with separate source families. Its test split checks pipeline behavior; it is not an untouched final evaluation set. The [public-source intake](data/public_source_intake_v1/README.md) records five sources and ten downloaded files, kept separate from training and retrieval pending verification. The [comparison plan](data/synthetic_pilot_v1/comparison_plan.json) specifies base, RAG, adapter, and adapter-plus-RAG arms; that four-arm comparison remains incomplete.

The [second synthetic batch](data/synthetic_batch_v2/README.md) adds three new programs: one training, one validation, and one test family. Independent Luna review and fresh pinned builds accepted all three after one semantic defect was rejected and corrected. This is a historical checkpoint; its runtime limits remain recorded in the batch evidence.

The [resumable dataset pipeline](DATASET_PIPELINE.md) now supports checkpointed replay or local Ollama generation, pinned technical/provenance gates, independent review receipts, and deterministic release export. Its three-program replay pilot passed real-compiler pause/resume and two-run byte-identical dataset checks. The optional Ollama generation interface has mocked-test coverage; current production uses saved outputs from native Luna agents, with no Qwen generation.

The [production dataset](data/luna_dataset_1800/README.md) targets 1,800 independently accepted examples with fixed train/validation/test families. [Progress](data/luna_dataset_1800/progress.json) identifies the current accepted snapshot, selected batch revisions, and remaining work. Failed candidates and reviews remain preserved; host checks do not imply device or GUI execution.

## Current-checkpoint RAG diagnostics — October 30, 2026

The successful [one-epoch tuning control](data/google_cloud_tuning/oom_diagnostic_results.md) used 381 training and 98 validation examples. Further fine-tuning is paused while the RAG pipeline is evaluated. Both baseline runs used the same exported BF16 checkpoint, firmware pin, container image, decoding settings, and retrieved evidence. Neither inference job trained or quantized the model.

| Build and static checks passed | Without RAG | With RAG |
| --- | ---: | ---: |
| [V1: model generates manifest and C](evidence/four_pillars_20261030_v1/model_scorecard.json) | 0/8 | 1/8 |
| [V2: harness supplies manifest; model generates C](evidence/four_pillars_20261030_scaffold_v2/staged_scorecard.json) | 0/8 | 3/8 |

V2 passed response-format and entry-point checks for all 16 generations. The RAG passes were event-flag repair, Manchester encoding, and firmware-version metadata. The remaining RAG compiler blockers were two missing headers, event-flag constants/arguments, the `compress_alloc` signature, and initializer braces under warnings-as-errors. V2 uses a supplied manifest, so the version-to-version change includes the scaffold/output-contract intervention. These are compilation/static results; application behavior was not executed. The eight cases are exposed diagnostic regressions, not a pristine holdout or a population estimate.

The [four-pillar audit](evidence/four_pillars_20261030_v1/results_summary.json) found reproducible indexing, a packed-typedef ingestion defect, development Hit@5 improving from 74% to 88% with hybrid retrieval, and only 31.7% mean required-definition coverage with zero complete bundles across the eight tasks. That coverage is a conservative symbol-definition proxy, not semantic sufficiency. The [manifest audit](evidence/four_pillars_20261030_v1/manifest_audit.json) verified correct `App(...)` syntax in all 381 training and 98 validation targets; generated JSON/YAML manifests were genuine inference failures. The API-name audit remains prefix-filtered, so a zero count does not prove valid signatures, constants, or absence of hallucinations.

Next work is complete SDK dependency bundles: valid include spellings, signatures, option/error enums, and full struct/union definitions. Add oracle-context and behavioral checks before deciding on further fine-tuning. The [comparison](evidence/four_pillars_20261030_scaffold_v2/comparison_v1_v2.json), [local checks](evidence/four_pillars_20261030_scaffold_v2/local_checks.json), [fresh 24-build SDK replay](evidence/four_pillars_20261030_scaffold_v2/git_replay_checks.json), and [budget ledger](evidence/four_pillars_20261030_scaffold_v2/budget_ledger.json) retain the evidence. Both GPU jobs finished; the conservative combined compute estimate was $6.76 against the approved $15 total. Final billing and ancillary charges were not reconciled.

After the SDK setup below, local replay uses no model or cloud calls. Choose a fresh output directory; preparation compiles eight scaffold smoke fixtures and scoring compiles the recorded model C against them:

```bash
uv run python -m pytest tests/test_four_pillars.py tests/test_checkpoint_baseline.py tests/test_scaffolded_baseline.py tests/test_fam_parser.py -q
uv run python -m flipperdev.evaluation.scaffolded_baseline prepare \
  --source-run evidence/four_pillars_20261030_v1 \
  --out /tmp/flipperdev-scaffold-replay
uv run python -m flipperdev.evaluation.scaffolded_baseline score \
  --run /tmp/flipperdev-scaffold-replay \
  --responses evidence/four_pillars_20261030_scaffold_v2/attempt_01/responses.jsonl
```

The frozen 570-row source export, tuning inputs, model responses, reference contexts, source files, and verification receipts are retained with source/license attribution. SDK caches, compiled binaries, editor caches, and account/billing setup screenshots stay local. Original local snapshots include hashes of those omitted artifacts; the comparison script explicitly reports which optional files are unavailable when replayed from Git. No GPU launch is part of the local replay commands.

## Setup and verification

The firmware checkouts are not committed. Clone the revisions from [`configs/firmware_pin.yaml`](configs/firmware_pin.yaml) next to this README:

```bash
git clone https://github.com/Next-Flip/Momentum-Firmware
git -C Momentum-Firmware checkout d3f89dfe2ef6b01839201598e9be1590cba80322
git clone https://github.com/flipperdevices/flipperzero-firmware
git -C flipperzero-firmware checkout 66613d2b46e4aa533aeaf8181d2a1e6566616a4e
uv sync --python 3.12 --extra build --extra rag
```

Run the repeatable checks as needed; the milestone gates build their prerequisites in order:

```bash
make help
make quick
make gate-1
make gate-2
make gate-3
```

`make quick` runs lightweight parser/filter checks without building firmware. `make gate-2` rebuilds generated artifacts in dependency order and can take several minutes. See the [working checklist](BUILD_WORKFLOW.md) for the evidence to save before calling a milestone complete.

---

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
