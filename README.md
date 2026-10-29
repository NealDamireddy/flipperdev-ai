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
| 4. Held-out base-model coding benchmark | Next decision gate; no A/B coding scorecard yet |
| 5–6. Verified pilot data and first QLoRA comparison | Planned |
| 7–8. Scaling, optional ablation, optional inference-agent expansion | Deferred |

Implementation and demonstration builds do not establish model quality. Milestone 4 compares the unmodified model on the same held-out coding tasks **without RAG (A)** and **with corrected RAG (B)**. Pilot training follows that baseline.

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
