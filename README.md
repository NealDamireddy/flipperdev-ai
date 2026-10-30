# FlipperDev AI

Flipper Zero application development on pinned **Momentum firmware**: a source-aware retrieval system, a compiler-backed coding harness, and a planned verified-data/fine-tuning experiment.

## Which document to open

| When you need… | Open… | Use it for… |
| --- | --- | --- |
| Your next task and its pass condition | [Build workflow](BUILD_WORKFLOW.md) | The short five-step path and commands |
| The purpose and current status of each milestone | [Training and fine-tuning master plan](TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map-october-28-2026) | Decisions, architecture, and later experiments |
| The full gate checklist | [Implementation plan §5](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) | Creating focused tickets and closing milestones |
| Evidence behind the Milestone 2 corrections | [Dated review](MILESTONE_2_REVIEW.md) and [benchmark JSON](MILESTONE_2_BENCHMARK_REVIEW.json) | Reproductions and the original review baseline; recheck against current code |
| The exact firmware/SDK versions | [Firmware pin](configs/firmware_pin.yaml) | Reproducible corpus, builds, and evaluations |

The plans formerly assigned different work to “Milestone 2.” The master plan now defines it as **firmware knowledge and RAG**; verified dataset generation is Milestone 5. Development agents may work in parallel; the initial product harness remains a single agent.

## Current build stage (see the master plan for updates)

| Milestone | Status |
| --- | --- |
| 1. Pinned corpus and uFBT foundation | Complete |
| 2. RAG and retrieval benchmark | Complete; `make gate-2` verified at `0e01c93` (16/16 tests pass) |
| 3. Baseline coding harness | Implemented; 8 harness tests pass (`make gate-3`) |
| 4. Held-out base-model coding benchmark | Historical A/B scorecard exists; trace mismatches and failed runs prevent effectiveness conclusions |
| 5. Verified data | Pilot checks complete; resumable native-Luna production dataset in progress |
| 6. First QLoRA comparison | Not run; training and reliable A/B/C/D evaluation remain pending |
| 7–8. Scaling, optional ablation, optional inference-agent expansion | Dataset scaling in progress; model training, ablation, and inference-agent expansion remain pending |

Implementation and demonstration builds do not establish model quality. Milestone 4 compares the unmodified model on the same held-out coding tasks **without RAG (A)** and **with corrected RAG (B)**. Pilot training follows that baseline.

The [synthetic pilot](data/synthetic_pilot_v1/README.md) contains 12 train, 3 validation, and 3 test rows with separate source families. Its test split checks pipeline behavior; it is not an untouched final evaluation set. The [public-source intake](data/public_source_intake_v1/README.md) records five sources and ten downloaded files, kept separate from training and retrieval pending verification. The [comparison plan](data/synthetic_pilot_v1/comparison_plan.json) specifies base, RAG, adapter, and adapter-plus-RAG arms; no training or comparison scores have been produced.

The [second synthetic batch](data/synthetic_batch_v2/README.md) adds three new programs: one training, one validation, and one test family. Independent Luna review and fresh pinned builds accepted all three after one semantic defect was rejected and corrected. This is a historical checkpoint; its runtime limits remain recorded in the batch evidence.

The [resumable dataset pipeline](DATASET_PIPELINE.md) now supports checkpointed replay or local Ollama generation, pinned technical/provenance gates, independent review receipts, and deterministic release export. Its three-program replay pilot passed real-compiler pause/resume and two-run byte-identical dataset checks. The optional Ollama generation interface has mocked-test coverage; current production uses saved outputs from native Luna agents, with no Qwen generation.

The [production dataset](data/luna_dataset_1800/README.md) targets 1,800 independently accepted examples with fixed train/validation/test families. [Progress](data/luna_dataset_1800/progress.json) identifies the current accepted snapshot, selected batch revisions, and remaining work. Failed candidates and reviews remain preserved; host checks do not imply device or GUI execution.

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
