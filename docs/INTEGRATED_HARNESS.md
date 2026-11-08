# Tuned model and hardware verification harness

The first integration connects the existing Qwen coding controller to the
independently installed hardware supervisor. The counter fixture exercises a
real generated app, rather than treating a successful compiler run as acceptance.
The supervisor authors acceptance bindings, independently reviews them, runs the
frozen hardware plan and reviews the resulting evidence using the explicitly configured
Chat Completions model. The default is the same `flipper-tuned` endpoint; each review
gets a fresh context. This is procedural separation, not an independent model family.

The development stage uses the provisioned Official 1.5.1 SDK and the existing
`flipper-tuned` endpoint. It permits eight coding turns, 25 tool calls, five
repair iterations and 128,000 total tokens. The integration uses the
selected SDK header packet and existing lexical RAG with dependency context, without a development specialist.
Momentum retrieval references are advisory; selected Official SDK declarations are authoritative. Host
behavior testing is explicitly NOT_RUN. Hardware assertions establish the sampled
counter behavior; they do not establish all possible event or failure behavior.

## Run

From the repository root, with both project environments installed:

```sh
export FLIPPER_OFFICIAL_UFBT_STATE_DIR=/absolute/path/to/official/ufbt-state

.venv/bin/python -m flipperdev.harness.integrated run \
  --task examples/integration/counter/task.json \
  --baseline examples/integration/counter/baseline.verify.json \
  --hardware-cli hardware/.venv/bin/flipper-hw \
  --run-dir .local/my-counter-run \
  --verifier-model flipper-tuned \
  --port /dev/cu.usbmodemYOUR_DEVICE
```

The default endpoint is `http://127.0.0.1:8766/v1`; override with `--base-url` and
`--model-id`. The existing cloud session supervisor owns deployment, estimated
spend limits and shutdown. This command does not allocate cloud resources or
assume that an endpoint is running. The verifier defaults to the configured tuned endpoint. `--verifier-provider codex`
is an explicit legacy option; it is not used by the default runtime. No provider is silently substituted.

A `run` invocation stops at BUILT by default; `--allow-hardware` explicitly authorizes
continuing onto the device. The separate `verify` command also explicitly requests
hardware execution. Keep inference available through contract and evidence review.

Use `--check` with a fresh run directory for SDK/header and baseline validation
without inference or USB operations. Use `--build-only` to stop at BUILT, then
invoke hardware verification while the inference session remains available:

```sh
.venv/bin/python -m flipperdev.harness.integrated verify \
  --run-dir .local/my-counter-run \
  --hardware-cli hardware/.venv/bin/flipper-hw \
  --verifier-model flipper-tuned \
  --port /dev/cu.usbmodemYOUR_DEVICE
```

An existing unfinished supervisor requires `verify --resume`. Recovery remains
owned by the existing hardware job engine. A completed result is returned without
rerunning the app. Interrupted model generation is not resumable by this bridge;
retain its evidence and start a new run explicitly. Hardware failures are
reported with their evidence; automatic hardware-feedback source repair is not
implemented in this first bridge.

## Artifact and acceptance boundary

`task.json`, `baseline.json`, `config.json` and `sdk.json` retain the selected
inputs. `development-result.json`, `development/` and `model/` record generation
and compilation. After build/static success, the bridge checks source freshness,
SDK identity, artifact hash and FAP target/API. It copies the exact FAP into
`handoff/`, replacing the baseline's reference source project with an artifact
path and SHA256. The hardware stage never rebuilds that reference project.

`handoff.json` hashes every handoff file. The supervisor separately freezes the
artifact, requirements, source context and baseline. The implementation model
cannot edit these through its source tools. `supervisor/` owns durable hardware
state and raw evidence. `status.json` reports the combined outcome.

Overall PASS requires supervisor PASS, hardware test PASS, required acceptance
PASS and a matching artifact hash. Build/static success alone is BUILT with
`overall_pass: false`. Cleanup failures or unfinished/rejected evidence review
cannot become overall PASS. Evidence files are integrity checks within the local
trusted workflow, not protection against unrestricted host tampering.

The counter plan checks zero, one, unchanged Up, every increment through eight,
ninth OK remaining eight, controlled exit, and reset on relaunch. Its fixed pixel
oracle requires the documented eight-cell geometry. The baseline's source-project
path exists only for offline validation and is replaced before hardware use.
Do not reuse this oracle for an arbitrary app or display layout.

For the first live run, return the Flipper to its home screen and leave its
buttons untouched while the hardware engine owns it. Firmware and idle-loader
checks are repeated by that engine before mutation.

## First live result

The [November 7 integration test](../evidence/integrated_counter_20261107/review.md)
passed 16 physical assertions and all eight required acceptance checks after
four Qwen turns. The verification agent also identified indefinite mutex waits
in the generated input callback. Accordingly, the summary labels its acceptance
scope and leaves full-request verification unestablished. The GPU job was
cancelled afterward at approximately $2.76 estimated compute.
