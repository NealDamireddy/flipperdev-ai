# Flipper Zero development and hardware verification

This repository contains two independently installable Python projects. Each
has its own dependencies, virtual environment and tests. Choose your workflow:

| Workflow | Start here | Package and entry point | Firmware / SDK profile |
| --- | --- | --- | --- |
| Source retrieval, application development, dataset and model experiments | [FlipperDev guide](docs/FLIPPERDEV.md) | `src/flipperdev`; `flipperdev-*` commands and `python -m flipperdev.harness.workbench` | Pinned Momentum development corpus and SDK; see [firmware pin](configs/firmware_pin.yaml) |
| USB observations, app builds, behavioral verification, durable jobs and controller | [Hardware guide](docs/HARDWARE.md) | `hardware/src/flipper_hardware`; `flipper-hw` or `python -m flipper_hardware` | Recorded Official 1.5.1 / API 88.2; separately provisioned [SDK pin](evidence/official_sdk_pin.json) |

The root `flipperdev-ai` project installs only `flipperdev`; the
[`hardware/` project](hardware/README.md) installs only `flipper_hardware`.
Neither project imports or requires the other. Installing either project does
not provision a firmware SDK.
Keep the SDK profiles separate and follow the selected guide's setup commands.
Compilation, offline tests and physical-device observations establish different
things; the guides identify the evidence and limits for each.
Browser Studio additionally requires this source checkout for its cloud service
script and gauge fixtures. Installing the wheel alone does not provide a standalone
Studio cloud/gauge workflow; see the [FlipperDev guide](docs/FLIPPERDEV.md#current-build-stage).

## Main branch and feature guides

`main` contains the integrated FlipperDev and hardware codebases. Start new work
from an updated `main`; merge completed changes back and remove inactive feature
branches after verification. The [branch audit](docs/evidence/branch_consolidation_2026-11-05.json)
records the November 5 consolidation.

- [Capability framework](docs/CAPABILITY_FRAMEWORK.md): fixed profiles, contracts and constrained navigation.
- [Autonomous supervisor](docs/SUPERVISOR.md): contract authoring, review and durable execution.
- [Build workflow](BUILD_WORKFLOW.md): application development and controller runs.
- [Integrated harness](docs/INTEGRATED_HARNESS.md): tuned-model builds handed to the hardware verification agent.

## Repository map

- `src/flipperdev/`: retrieval, coding workbench, dataset pipeline and evaluation.
- `hardware/src/flipper_hardware/`: device transport, builds, verification and durable jobs.
- `docs/`: workflow guides and hardware interface references. The root [project brief](PROJECT_BRIEF.md) describes the historical hardware harness assignment.
- `tests/`: FlipperDev tests; `hardware/tests/`: hardware tests. FlipperDev corpus and SDK checks need local dependencies.
- `data/`: retained dataset releases, provenance and experiment inputs. [Production dataset](data/luna_dataset_1800/README.md) and `progress.json` identify the current export.
- `evidence/`: historical verification and model evaluation records. Some original raw captures and intermediate exports were pruned; retained reports describe their limits.
- `examples/`: development examples; `hardware/cases/`, `hardware/examples/` and `hardware/experiments/`: hardware fixtures and campaigns.

## Install and test separately

For FlipperDev, run from the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
make test-offline PYTHON=python
```

For hardware, use a separate terminal/environment and project directory:

```sh
cd hardware
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
make test-offline PYTHON=python
```

With each project's existing `.venv`, `make test-offline` uses that environment
by default. FlipperDev selects individual offline tests with
`not corpus and not ufbt and not artifacts`, retaining offline checks in mixed
modules. `make test-integration` selects the complementary marked checks after
their corpus, SDK and generated-evidence prerequisites are provisioned. Hardware tests
use fake transports and synthetic captures. Live device operations and SDK builds
are separate; follow the [FlipperDev guide](docs/FLIPPERDEV.md#setup-and-verification)
or [hardware guide](docs/HARDWARE.md#setup) for those prerequisites.
