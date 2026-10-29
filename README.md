# FlipperDev AI

Version-pinned RAG, verified synthetic data, PEFT fine-tuning, and a single-agent
build/debug harness for Flipper Zero app development on **Momentum firmware**.

- Architecture & training plan: [`TRAINING_AND_FINETUNING_MASTER_PLAN.md`](TRAINING_AND_FINETUNING_MASTER_PLAN.md)
- Workspace audit & tooling plan: [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md)
- Every firmware/SDK revision is pinned in [`configs/firmware_pin.yaml`](configs/firmware_pin.yaml).

## Setup

The firmware checkouts are **not** committed. Clone them next to this README at the pinned commits:

```bash
git clone https://github.com/Next-Flip/Momentum-Firmware && git -C Momentum-Firmware checkout d3f89dfe2ef6b01839201598e9be1590cba80322
git clone https://github.com/flipperdevices/flipperzero-firmware && git -C flipperzero-firmware checkout 66613d2b46e4aa533aeaf8181d2a1e6566616a4e
```

Python environment (requires [uv](https://docs.astral.sh/uv/)):

```bash
uv sync --python 3.12 --extra build
```

## Milestone 1 commands

```bash
uv run flipperdev-audit          # build data/corpus/{manifest.jsonl,apps.jsonl,manifest_summary.json}
uv run flipperdev-ufbt-smoke     # download pinned SDK (sha256-verified) and build a reference app
uv run pytest                    # unit + corpus integration tests
```
