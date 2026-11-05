# Milestone 3 independent review

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

The reviewer exercised the Python controller with a filesystem-backed offline
Flipper and a scripted reasoning provider. The lead owns the signed-in CLI
calls and physical USB operations. This separation lets the reviewer compare
live receipts with the independently established behavior.

## Offline checks

The 21 independent cases cover frozen inputs, append-only extensions, device
cleanup, proposal scope and size budgets, result authority, evidence references,
controller locking, and recovery. They run with the normal `pytest` entry point
and require neither device access nor a model login.

- Tests remove the original spec and app and modify the original context after
  creation. The accepted job keeps the original mandatory checks and uses the
  frozen app and context. An appended command and assertion execute separately.
- Proposals that replace the app, rewrite assertions, reuse a step ID, install a
  file, or exceed the wait budget stop before creating a job or claiming USB.
  Absolute/escaping and hidden context paths, symlinks, and oversized text are
  rejected at ingestion. The selected content is still the operator's input.
- A wrong mandatory expectation stays FAIL when an advisory summary claims
  success, an analysis tries to add `test_verdict: PASS`, or its citation is an
  unknown path. A malformed report blocks analysis without erasing the durable
  FAIL. A spent analysis call and an archived job cannot trigger reinstallation.
- Subprocesses receive SIGKILL at a reserved proposal, after durable job creation,
  after a partial upload, and during analysis of a terminal FAIL. Resuming uses
  the reserved budgets and original job. A replacement UID cannot remove the
  partial file. The original UID can recover it and run a fresh attempt. A
  concurrent process can read status and cannot mutate the active controller.
- Editing the working budget after creation fails its comparison with the frozen
  objective before calling a provider or opening the device.

## Findings resolved during review

The first implementation accepted an explicitly named `.env` file and a context
path outside the objective directory. The final context checks reject both
before reading contents. The working objective and limits are compared with the
hashed frozen manifest. A completed job's verdict remains visible after a
report parsing error, and the controller records job identity before executing
so that a missing job after analysis failure cannot be recreated on resume.

The adapter uses a minimal environment, an empty working directory, ChatGPT
login, read-only sandboxing, and explicit CLI tool settings. It rejects unexpected
stream events and bounds prompt, events, diagnostics, response, and subprocess
runtime. The event checks depend on the CLI emitting its observed event types.
A controller SIGKILL can leave a dispatched request in flight briefly. The
reservation is durable and is counted on resume.

## Installed package and live results

The full offline suite passed 326 tests, including the 21 independent cases.
`git diff --check` passed for the implementation. The 0.6.0 wheel's SHA-256 was
`6ead237494ecf1e309b073ffd84f1a9ba3d21b0188ae1da6bdc2aad4c50cdf37`.
All 16 Python modules match the repository and the files installed in a
scratch virtual environment outside the checkout. Running installed help
with a scrubbed environment showed all four controller commands. Wheel
runtime dependencies remain pyserial and Pillow.
[Wheel](controller_package/flipper_hardware_harness-0.6.0-py3-none-any.whl)

The installed controller completed four `gpt-5.6-sol` turns with Codex CLI
0.147.0 and ChatGPT login. Each audit recorded `--strict-config`, explicit tool
settings, return code 0, and a completed event stream without tool events.
I matched the transmitted source with the checked-in C source and checked that
requests excluded the device UID and checkout path. All analysis citations
resolved to the corresponding request evidence IDs. Both attempt receipt
hashes match their analysis contexts. Early smoke calls for `gpt-6.1-sol` did
not complete a reasoning turn. The lead confirmed that this account's Codex CLI
rejected that model and explicitly selected the working runtime model.

- **Positive objective.** The model appended 11 steps and three assertions.
  The accepted specification and the job's frozen specification retain the
  exact baseline app, cleanup, steps, and assertions. All six baseline and
  three generated assertions passed on the Flipper. I decoded both generated
  PNGs and checked all eight cell centers. Every center was white after relaunch.
  After two OK presses, the first two were black and the other six were white.
  The generated exit assertion saw an idle loader. The process returned 0.
  [Proposal](controller_live/positive/model-001/response.json) ·
  [Attempt](controller_live/positive/job/attempts/0001/report.json) ·
  [Analysis](controller_live/positive/model-002/response.json)
- **Deliberate mismatch.** The model proposed no changes. The baseline still
  expected a black center at `(9,40)`. The physical PNG and deterministic
  assertion observed white there while the frame pixel was black. The first
  assertion failed and five later assertions were skipped. The job issued one
  bounded Back gesture and verified uninstall. The analysis cited the mismatch
  and retained the terminal FAIL. The process returned 1.
  [Proposal](controller_live/negative/model-001/response.json) ·
  [Attempt](controller_live/negative/job/attempts/0001/report.json) ·
  [Analysis](controller_live/negative/model-002/response.json)

Both job databases passed SQLite integrity checks and record the completed
case and uninstall events. The artifact SHA-256 digests and sizes matched for
all 135 indexed attempt files. Both uninstall readbacks match their respective
frozen FAP bytes. Repeating each terminal invocation with an invalid provider
executable and device path returned the original verdict. The independent
read-only receipt used the installed wheel, confirmed the same device UID, and
recorded the idle loader. I matched its raw storage stat request for the shared
temporary FAP path to command ID 3 and the raw `STORAGE_NOT_EXIST` reply.
[Final hardware observation](controller_live/final_check/final.json)

The receipts support the planned positive and deliberately failing acceptance
scenarios. Controller crash recovery was exercised offline. The physical runs
establish the recorded Counter assertions and cleanup for this firmware and
installed CLI configuration.
