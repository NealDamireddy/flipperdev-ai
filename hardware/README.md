# Flipper Hardware Harness

An independently installable Flipper Zero verification tool. It provides the
`flipper-hw` CLI, deterministic verification cases, durable jobs and recovery,
and a bounded optional controller. Runtime dependencies are Pillow and pyserial;
the package does not import or install FlipperDev.

Use Python 3.11–3.13 on macOS or Linux. Durable stores use POSIX file locking.
Run these commands from this `hardware/` directory:

```sh
uv sync --locked --python 3.12 --extra test
make test-offline
make validate
```

Alternatively, create a separate virtual environment and install with pip:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install '.[test]'
make test-offline
```

The offline suite uses simulated devices, replayed bytes, and fake build/model
executables. It does not connect to USB, call a model, or download an SDK. A native
C compiler enables the Coach Watch storage-fault test; that test skips if none is
available. `make test-offline PYTHON=python` supports an already active environment.

## Standalone distribution

```sh
uv build
python3.12 -m venv /tmp/flipper-hardware
/tmp/flipper-hardware/bin/python -m pip install dist/flipper_hardware_harness-0.7.0-py3-none-any.whl
/tmp/flipper-hardware/bin/flipper-hw --help
```

The wheel contains only the runtime package. The source distribution additionally
contains this project's tests, offline fixtures, cases, example sources, scripts,
and pinned experiments. Installed CLI commands work outside this checkout; pass
an explicit case/objective path. Paths inside a verification spec resolve relative
to that spec, and controller context paths resolve relative to its objective.

## Validate and verify

Validation checks local inputs without claiming USB:

```sh
.venv/bin/flipper-hw validate cases/counter.verify.json
.venv/bin/flipper-hw validate cases/pomodoro.verify.json
```

Source builds require a separately provisioned, pinned uFBT SDK and ARM toolchain.
The optional `.[build]` extra installs the launcher; it does not provision an SDK.
Provide both paths explicitly. The selected examples target Official 1.5.1,
API 88.2, protobuf 0.25.

```sh
.venv/bin/flipper-hw verify cases/counter.verify.json \
  --ufbt /absolute/path/to/ufbt --sdk-dir /absolute/path/to/ufbt-home \
  --evidence-dir .local/counter-run
```

`verify` installs and exercises the app on the connected device and performs
scoped teardown. Use a fresh evidence directory and the intended device. It
refuses preexisting app/data paths and preserves failures and unknown files.
The negative counter case deliberately fails an assertion to exercise teardown.

The `controller-counter*.objective.json` examples add bounded model reasoning
above verification. Controller execution separately requires an authenticated
Codex CLI; installing this package or running its offline tests does not invoke it.

## Included sources and evidence

- `cases/` contains source-built Counter and selected-binary Pomodoro cases.
- `examples/` contains Counter source and lower-level execution cases.
- `experiments/` preserves pinned Coach Watch/Pomodoro snapshots, licenses,
  patches, selected FAPs, and build receipts.
- `scripts/` contains explicit device campaigns, scoped cleanup, and hardware
  acceptance/fault-injection drivers. These are separate from offline tests.
- `tests/fixtures/` contains two small historical replay assets with provenance.

Historical acceptance documents and device captures remain in the parent
repository's `evidence/` directory or its recorded Git archive. Old build receipts
retain their original host paths. They are historical records, not local SDK
configuration. This project can be installed and tested without those records.

## Mandatory capability profiles (0.7.0)

Interactive apps and explicit-save settings now have fixed required-check templates, guarded screen observations, and a navigation-only controller objective v2. See [contracts and examples](contracts/README.md) and the [framework guide](../docs/CAPABILITY_FRAMEWORK.md). Physical acceptance remains blocked by the firmware mismatch; this release has offline validation only.
