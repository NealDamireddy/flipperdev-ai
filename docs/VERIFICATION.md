# Standalone verification CLI

Run shell commands from `hardware/` with its independently installed environment; see [hardware setup](HARDWARE.md#setup).

`flipper-hw verify` is the deterministic executor for the first stage of the
[standalone-system roadmap](ROADMAP.md). A test specification supplies both the
actions and expectations. It needs Python and USB access, not Codex, ChatGPT,
an agent host, or an API key. It uses text CLI and USB RPC internally. It is not
yet the autonomous test-planning agent described in stage 3.

## Install and run

For the existing checkout, use `.venv/bin/flipper-hw`. To install elsewhere, build
and install the Python wheel in a virtual environment:

```sh
uv build --wheel
python3 -m venv /path/to/test-system
/path/to/test-system/bin/python -m pip install dist/flipper_hardware_harness-0.6.1-py3-none-any.whl
/path/to/test-system/bin/flipper-hw --help
```

The wheel contains the executor/backend; test specifications, application inputs,
and SDKs are separate inputs. Current device leasing requires a POSIX host with
`lsof`, `flock`, and serial exclusivity support. Python 3.11–3.13 is required.

From the `hardware/` project directory:

```sh
# Validate without claiming USB or invoking a build.
.venv/bin/flipper-hw validate cases/counter.verify.json

# Build from source, install, verify, and remove the temporary app.
.venv/bin/flipper-hw verify cases/counter.verify.json \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt \
  --evidence-dir evidence/my_counter_run

# Run the same lifecycle using an already built, pinned public-app artifact.
.venv/bin/flipper-hw verify cases/pomodoro.verify.json \
  --evidence-dir evidence/my_pomodoro_run
```

Use a new evidence directory for each invocation. Close qFlipper and disconnect
Flipper Lab, and return the device to its home screen. Do not operate it or run
another device-side filesystem writer while a verification is active. If multiple
devices are connected, select one with `--port` after `flipper-hw discover`.

The counter spec uses a new installation path, leaving earlier Counter fixture
installations outside its cleanup scope. The Pomodoro spec requires its existing
test app and test-data directory to be absent. A preexisting path is an error,
not permission to replace it.

## Specification contract

The strict JSON object has exactly these fields:

| Field | Meaning |
| --- | --- |
| `version` | Manifest version, currently `1` |
| `name` | Human-readable test name |
| `app` | Either `{project, remote}` or `{artifact, sha256, remote}` |
| `fixture_roots` | Explicit isolated `/ext/apps_data/hw_verify_...` namespaces |
| `cleanup` | Declared `files`, `directories`, and `back_presses` budget (0–4) |
| `case` | Inline versioned case with `name`, `steps`, and `assertions` |

Local project/artifact paths are relative to the spec file. Remote application
paths use the existing harness-owned FAP allowlist. The entire case is validated
before build or device access. Cleanup declarations must cover every fixture root
and intermediate directory; case file mutations must target declared files.
The case cannot install another app or launch a different target.

`app.project` requires explicit `--ufbt` and `--sdk-dir` arguments. The source is
staged and compiled by the existing build adapter. `app.artifact` requires a
SHA-256 match and valid bounded FAP. Either route retains the exact install input
in the evidence directory. Source builds execute trusted local build code; this
release does not sandbox arbitrary downloaded applications.

See the complete [counter](../hardware/cases/counter.verify.json) and
[Pomodoro](../hardware/cases/pomodoro.verify.json) specifications for executable examples.

## Steps and assertions

Case version 2 retains the existing diagnostic, logging, screenshot, button,
launch, close, and wait actions, and adds:

- `read_fixture` with `remote_path`.
- `write_new_fixture` with `remote_path` and `hex` bytes.
- `remove_fixture_file` with `remote_path` and `expected_sha256`.

Fixture mutations require an idle loader in the verification workflow. Button
input requires an observed app matching the verified launch. Cleanup cannot
silently spend additional Back presses outside its declared budget.

New assertions are `file_hex`, `file_sha256`, and `file_size` against a
`read_fixture` step, and `screen_region_equals` against an earlier screenshot.
File checks inspect captured bytes independently of the receipt's claimed hash.
Screen equality checks actual pixels within the declared region:

```json
{
  "step": "reloaded",
  "check": "screen_region_equals",
  "expected": {"step": "saved_settings", "x": 0, "y": 0, "width": 128, "height": 64}
}
```

Text output and explicit pixel assertions remain available. The older counter
oracle remains for compatibility; the new counter spec uses generic pixel and
region checks. Region equality does not establish the semantic correctness of
the original reference screen. A human or later visual oracle must supply that
meaning; the core does not claim general screen understanding.

Version 2 allows at most 500 steps and 500 assertions. Individual waits/log
captures are bounded to 60 seconds, with a combined declared wait/log budget of
600 seconds. Operation timeouts and step counts also bound execution; a durable
wall-clock job scheduler belongs to stage 2. Version 1 retains its existing limits.

## Outcomes and evidence

| Overall status | Exit code | Meaning |
| --- | ---: | --- |
| `PASS` | 0 | Assertions passed and teardown completed |
| `FAIL` | 1 | An expected behavior did not match; teardown completed |
| `ERROR` | 2 | Invalid input, build/transport failure, or incomplete cleanup |
| `OBSERVATION` | 3 | Actions ran but no assertions established a pass |

Successful `validate` returns `OK` and exit 0. On failure, later steps/assertions
are marked skipped. A cleanup failure changes the overall result to ERROR while
preserving `test_verdict`; it does not erase the underlying failed expectation.

Each run writes a machine-readable `report.json`, human-readable `summary.md`,
spec snapshot, exact FAP, optional build/source records, screenshots, file
readbacks, and raw serial evidence. Checkpoints record setup/install intent.
This is not an automatic crash-resume protocol. Raw traffic can contain device
identifiers and application data; evidence remains local unless you share it.

The [negative counter spec](../hardware/cases/counter-negative.verify.json) deliberately
expects the wrong initial pixel. Run it with the same build arguments to check
that the system returns FAIL (exit 1), skips subsequent steps, and still removes
the temporary app. A FAIL for that particular fixture is the intended result.

## Cleanup and limits

The executor claims one serial lease, checks an idle loader, and proves the app
path and data roots are absent before installation. It tracks the verified
artifact and attempts teardown after failures as well as success. Declared
files require readback/hash verification; directories must be empty and are
deleted nonrecursively. The installed FAP must still match its expected hash.
Unknown contents or changed binaries are reported rather than erased.

Firmware has no atomic conditional write/delete. Exclusive host access and
absence of competing device-side writers remain required. A loader title cannot
uniquely identify two simultaneously substituted apps with identical titles.
The observed intermittent CLI log-cancellation timeout is still unresolved;
the system fails closed on an unconfirmed boundary. Unattended reconnection,
crash recovery, and device scheduling are the next milestone.
