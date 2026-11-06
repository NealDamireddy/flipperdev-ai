# FlipperDev AI guide

Flipper Zero application development on pinned **Momentum firmware**: a source-aware retrieval system, a compiler-backed coding harness, and verified-data/fine-tuning experiments.

The [local agent workbench](AGENT_BUILD_WORKFLOW.md) exposes project scaffolding,
SDK lookup, guarded edits, compilation and evidence handoffs to any assistant through
`python -m flipperdev.harness.workbench`. It makes no model/API calls; a local tuned
model can use it independently, with frontier assistance optional. Compilation and
static checks are reported separately from untested runtime/device behavior.

[Repository overview](../README.md) · [Hardware guide](HARDWARE.md)

Commands in this guide run from the repository root. Install this root project independently of `hardware/`; its environment contains only the FlipperDev package and dependencies. This workflow uses the pinned Momentum SDK; the hardware guide uses a separate Official SDK profile.

## Which document to open

| When you need… | Open… | Use it for… |
| --- | --- | --- |
| Your next task and its pass condition | [Build workflow](../BUILD_WORKFLOW.md) | Workstreams, remaining gates and commands |
| The purpose and current status of each milestone | [Current execution map](../TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map) | Evidence-backed status, remaining gates, and later experiments |
| The full gate checklist | [Implementation plan §5](../IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) | Creating focused tickets and closing milestones |
| Evidence behind the Milestone 2 corrections | [Dated review](../MILESTONE_2_REVIEW.md) and [benchmark JSON](../MILESTONE_2_BENCHMARK_REVIEW.json) | Reproductions and the original review baseline; recheck against current code |
| The exact firmware/SDK versions | [Firmware pin](../configs/firmware_pin.yaml) | Reproducible corpus, builds, and evaluations |
| Current tuned-model RAG results and remaining failures | [V1/v2 comparison](../evidence/four_pillars_20261030_scaffold_v2/comparison_v1_v2.json) | Eight paired diagnostic tasks, staged compiler checks, and cost receipts |

The plans formerly assigned different work to “Milestone 2.” The master plan now defines it as **firmware knowledge and RAG**; verified dataset generation is Milestone 5. Development agents may work in parallel; the initial product harness remains a single agent.

## Current build stage

The [master plan's current execution map](../TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map)
is the status authority. Development tooling, a selected 570-row dataset, and a
successful one-epoch tuning control exist. The 1,800-row dataset target and the
controlled base/RAG/adapter/adapter-plus-RAG effectiveness comparison remain
incomplete. Counts and historical checks below describe retained evidence, not
an active generation job or a fresh verification of the current working tree.

The [controller ledger](evidence/controller_workflow_20261104.json) records three
live engineering cases with SDK builds and constrained host behavior checks.
These do not establish a general success rate, physical-device behavior, or a
live test of the browser Studio. The [agent workflow](AGENT_BUILD_WORKFLOW.md)
describes each interface's acceptance limits.

Studio requires this source checkout: its cloud supervisor and gauge fixtures
live under `tools/cloud_workflow/` and `examples/`, outside the installed Python
package. A wheel installation exposes `flipperdev-studio` and its UI assets, but
does not provide a standalone cloud/gauge workflow. Follow the checkout launch
instructions in the agent workflow; SDK and authenticated services are separate
prerequisites.

Implementation and demonstration builds do not establish model quality. Milestone 4 targets the unmodified model on the same held-out coding tasks **without RAG (A)** and **with corrected RAG (B)**. The current-checkpoint diagnostics below do not complete that base-model comparison.

The [synthetic pilot](../data/synthetic_pilot_v1/README.md) contains 12 train, 3 validation, and 3 test rows with separate source families. Its test split checks pipeline behavior; it is not an untouched final evaluation set. The [public-source intake](../data/public_source_intake_v1/README.md) records five sources and ten downloaded files, kept separate from training and retrieval pending verification. The [comparison plan](../data/synthetic_pilot_v1/comparison_plan.json) specifies base, RAG, adapter, and adapter-plus-RAG arms; that four-arm comparison remains incomplete.

The [second synthetic batch](../data/synthetic_batch_v2/README.md) adds three new programs: one training, one validation, and one test family. Independent Luna review and fresh pinned builds accepted all three after one semantic defect was rejected and corrected. This is a historical checkpoint; its runtime limits remain recorded in the batch evidence.

The [resumable dataset pipeline](../DATASET_PIPELINE.md) now supports checkpointed replay or local Ollama generation, pinned technical/provenance gates, independent review receipts, and deterministic release export. Its three-program replay pilot passed real-compiler pause/resume and two-run byte-identical dataset checks. The optional Ollama generation interface has mocked-test coverage; current production uses saved outputs from native Luna agents, with no Qwen generation.

The [production dataset](../data/luna_dataset_1800/README.md) targets 1,800 accepted examples with fixed train/validation/test families. [Progress](../data/luna_dataset_1800/progress.json) selects 570 accepted rows (381 train, 98 validation, 91 test), representing 520 unique answers, with 1,230 rows remaining toward the target. It identifies selected batch revisions and the current export; do not sum historical revisions. Retained candidates, review receipts and build logs record their limits; some historical aggregate copies and binary products are omitted as described in the dataset's retention notes. Host checks do not imply device or GUI execution.

## Current-checkpoint RAG diagnostics — October 30, 2026

The successful [one-epoch tuning control](../data/google_cloud_tuning/oom_diagnostic_results.md) used 381 training and 98 validation examples. Further fine-tuning is paused while the RAG pipeline is evaluated. Both baseline runs used the same exported BF16 checkpoint, firmware pin, container image, decoding settings, and retrieved evidence. Neither inference job trained or quantized the model.

| Build and static checks passed | Without RAG | With RAG |
| --- | ---: | ---: |
| [V1: model generates manifest and C](../evidence/four_pillars_20261030_v1/model_scorecard.json) | 0/8 | 1/8 |
| [V2: harness supplies manifest; model generates C](../evidence/four_pillars_20261030_scaffold_v2/staged_scorecard.json) | 0/8 | 3/8 |

V2 passed response-format and entry-point checks for all 16 generations. The RAG passes were event-flag repair, Manchester encoding, and firmware-version metadata. The remaining RAG compiler blockers were two missing headers, event-flag constants/arguments, the `compress_alloc` signature, and initializer braces under warnings-as-errors. V2 uses a supplied manifest, so the version-to-version change includes the scaffold/output-contract intervention. These are compilation/static results; application behavior was not executed. The eight cases are exposed diagnostic regressions, not a pristine holdout or a population estimate.

The [four-pillar audit](../evidence/four_pillars_20261030_v1/results_summary.json) found reproducible indexing, a packed-typedef ingestion defect, development Hit@5 improving from 74% to 88% with hybrid retrieval, and only 31.7% mean required-definition coverage with zero complete bundles across the eight tasks. That coverage is a conservative symbol-definition proxy, not semantic sufficiency. The [manifest audit](../evidence/four_pillars_20261030_v1/manifest_audit.json) verified correct `App(...)` syntax in all 381 training and 98 validation targets; generated JSON/YAML manifests were genuine inference failures. The API-name audit remains prefix-filtered, so a zero count does not prove valid signatures, constants, or absence of hallucinations.

The October 30 recommendation was complete SDK dependency bundles: valid include spellings, signatures, option/error enums, and full struct/union definitions, followed by oracle-context and behavioral checks. Later controller work supplies pinned header packets and host behavior drivers; the [current execution map](../TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map) identifies what remains unproven. The [comparison](../evidence/four_pillars_20261030_scaffold_v2/comparison_v1_v2.json), [local checks](../evidence/four_pillars_20261030_scaffold_v2/local_checks.json), [fresh 24-build SDK replay](../evidence/four_pillars_20261030_scaffold_v2/git_replay_checks.json), and [budget ledger](../evidence/four_pillars_20261030_scaffold_v2/budget_ledger.json) retain the evidence. Both GPU jobs finished; the conservative combined compute estimate was $6.76 against the approved $15 total. Final billing and ancillary charges were not reconciled.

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

For dependency-light offline checks, use a root-project environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
make test-offline PYTHON=python
```

The offline subset selects individual tests with
`-m 'not corpus and not ufbt and not artifacts'`; mixed modules retain their
offline checks. Installed SDKs do not change that selection. After provisioning
the required corpus, SDK and generated evidence, `make test-integration` selects
the complementary `corpus or ufbt or artifacts` checks. It does not provision
those prerequisites. The optional `build` extra supplies uFBT and `rag` supplies
embedding dependencies; neither installs the hardware project.

The setup below provisions the full development environment.

The firmware checkouts are not committed. Clone the revisions from [`configs/firmware_pin.yaml`](../configs/firmware_pin.yaml) at the repository root (the directory containing `pyproject.toml`):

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

`make quick` runs lightweight parser/filter checks without building firmware. `make gate-2` rebuilds generated artifacts in dependency order and can take several minutes. See the [working checklist](../BUILD_WORKFLOW.md) for the evidence to save before calling a milestone complete.
