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
/tmp/flipper-hardware/bin/python -m pip install dist/flipper_hardware_harness-0.8.0-py3-none-any.whl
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

Interactive apps and explicit-save settings now have fixed required-check templates, guarded screen observations, and a navigation-only controller objective v2. See [contracts and examples](contracts/README.md) and the [framework guide](../docs/CAPABILITY_FRAMEWORK.md). The capability framework has offline validation only; its historical firmware gate and evidence are recorded in the framework guide.

## Required app acceptance (v0.7)

Version 2 verification specs opt into a fixed eight-check policy and bind app-specific
readiness, response, and exit observations. `flipper-hw policies` lists the policy;
`flipper-hw capabilities` lists optional additional coverage. See
[required checks and contracts](../docs/REQUIRED_CHECKS.md) and
[cases/counter.required.verify.json](cases/counter.required.verify.json).

Reports preserve `test_verdict` and separately expose `acceptance.verdict` and
per-check evidence. Version 1 reports acceptance `NOT_REQUESTED`. Treat an app as
accepted only when acceptance is `PASS`; successful commands or cleanup alone
cannot establish acceptance. These checks run deterministically without an LLM.

## Autonomous acceptance supervisor (v0.8)

`flipper-hw supervisor-create`, `supervisor-run`, `supervisor-resume`, and
`supervisor-status` orchestrate contract authoring, independent review, durable
hardware execution, and evidence review. See [the supervisor guide](../docs/SUPERVISOR.md)
and `supervisor-pomodoro.objective.json`. Expected test values remain frozen.

Capability profile compilation produces version 1 verification specs with version 2
`capabilities` metadata. These report `capability_summary` separately from the
version 2 verification spec acceptance policy; a complete capability summary does
not establish `acceptance.verdict = PASS`.
