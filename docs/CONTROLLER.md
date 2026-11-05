# Standalone agent controller

Run shell commands from `hardware/` with its independently installed environment; see [hardware setup](HARDWARE.md#setup).

The controller accepts an objective and a required verification baseline, asks a
reasoning provider for additional checks, executes the resulting test through a
durable hardware job, and requests an evidence-based analysis. The first
provider is the signed-in Codex CLI. This is a terminal program; the desktop app
and this development conversation are not part of its execution loop.

## Model access

Install Codex CLI and sign in using ChatGPT. The supported non-interactive
interface reuses that login. The adapter does not create an API key or fall back
to API billing. Availability and usage limits remain those of the account;
controller call limits do not measure the account's remaining subscription quota.
See [official non-interactive documentation](https://learn.chatgpt.com/docs/non-interactive-mode)
and [authentication](https://learn.chatgpt.com/docs/auth?surface=cli).

The deterministic Python job engine does not depend on Codex. The controller's
reasoning adapter is a separate Python interface, so a future local-model or
hosted-API implementation can replace it without rewriting USB control,
assertions, cleanup, or job recovery. Those providers are not included yet.

## Run from Terminal

From `hardware/` with its package installed and local SDK provisioned:

```sh
flipper-hw controller-create controller-counter.objective.json \
  --controller-dir .local/counter-controller \
  --ufbt .venv/bin/ufbt --sdk-dir .local/ufbt
flipper-hw controller-run .local/counter-controller --model gpt-5.6-sol
flipper-hw controller-status .local/counter-controller
```

Use a new controller directory for each new objective. Creation builds and freezes
inputs without opening USB or calling a model. Disconnect Flipper Lab and close
qFlipper before running. `--port /dev/...` selects a device; `--codex /path/to/codex`
selects the CLI executable. After a process interruption, inspect status and use
`controller-resume` with the same directory. Resume reuses the recorded proposal
and durable job, and preserves spent model and execution budgets.

The sample `controller-counter-negative.objective.json` deliberately contains a
wrong baseline expectation. Run it in a separate directory to verify failure
reporting. It is supposed to return FAIL, not PASS.

This release was tested with Codex CLI 0.147.0 and explicit runtime model
`gpt-5.6-sol`, which is also its default. The local subscription CLI rejected
`gpt-6.1-sol`; that failed request is retained in acceptance evidence. Model
availability can differ across clients and accounts. Use `--model` to select
another supported model deliberately; the adapter never substitutes a model or
switches to API billing after an error. The development builders' model choice
is separate from this runtime setting.

`controller.json` records durable phase, consumed model calls, accepted proposal,
and job binding. `model-NNN.context.json` stores each input snapshot; provider
subdirectories retain schema, response, sanitized event types, token counters
when reported, and audit status. The `job/` directory contains the full durable
hardware evidence. Preserve the complete directory, including SQLite sidecars.
JSON output distinguishes `controller_state`, authoritative `test_verdict`, and
advisory `analysis`. Provider errors stop progression and require explicit resume;
FAIL remains terminal even if an explanation sounds positive. Once the job has a
terminal verdict, the process exit code reflects that verdict (PASS 0, FAIL 1),
even when analysis fails. Automation must also inspect `controller_state`,
`analysis`, and model-call states to require a completed explanation. Before a
terminal job exists, controller errors return 2. The model's `next_action` is
advisory; `operator` does not change the hardware verdict.

## Replace the reasoning backend

Implement the `ReasoningProvider` protocol in `flipper_hardware.reasoning`:

```python
class MyProvider:
    def complete(self, phase, context, evidence_dir, timeout):
        # Return an append-only proposal or evidence-referenced analysis.
        ...
```

Pass the instance as `provider=` to `run_controller` or `resume_controller`.
The `proposal` response has `rationale`, `steps`, and `assertions`; `analysis`
has `summary`, `findings` (each with `observation` and `evidence` IDs), and
`next_action` (`stop` or `operator`). Provider implementations must enforce their
own call timeout and output limits and preserve audit evidence. Core validation,
immutable baseline checks, job ownership, and authoritative verdicts still apply.
The command-line frontend currently selects only the Codex adapter; adding
another provider's configuration is a separate integration step.

## What the model may decide

The objective names a trusted baseline and explicit text context files. The
controller freezes those inputs, plus the compiled or supplied app. Baseline
steps, expected values, app identity, and cleanup scope are mandatory. The model
returns only additional steps and assertions plus its rationale. The complete
specification must pass ordinary validation and controller budgets before USB
use. An objective is a natural-language request; it is not itself an executable
oracle. Review generated assertions when deciding whether they cover your intent.

After execution, the model receives selected structured observations with stable
evidence IDs. Its explanation is separately labeled from the deterministic job
verdict. A convincing explanation cannot promote FAIL to PASS or erase a cleanup
error. Bad or unavailable analysis must leave the hardware result inspectable.
A failed baseline requires a separately reviewed specification revision and a
new run, rather than an automatic change to its expectation.

## Boundaries

The controller operates one objective at a time, with persistent local state and
an exclusive lease. Existing durable jobs handle device identity, attempts,
recovery, and scoped cleanup. Only declared application paths may be mutated.
Source builds are trusted local code; this is not an arbitrary-download sandbox.

Budgets limit model requests, per-call time, test actions and assertions,
declared waits, attempts, and recoveries. Hardware I/O and builds have their own
timeouts. These limits are not a global wall-clock deadline or a spending cap.
Unexpected ownership or exhausted budgets produce an explicit stop requiring
operator attention. Keep the controller directory and job evidence together on
a trusted local filesystem.

A successful run establishes only its executed assertions. The controller does
not yet autonomously repair source, grade arbitrary screenshots, schedule a
fleet, prove power-loss recovery, or interpret every Flipper application.
