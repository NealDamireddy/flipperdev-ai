# Autonomous acceptance supervisor

The supervisor runs contract authoring, an independent contract review, hardware
execution, and evidence review as one durable workflow. It requires a trusted app
artifact or build project, an immutable test plan with meaningful expected values,
a natural-language objective, and selected source context. It does not invent an
entire app test oracle from a goal alone.

The runtime is the standalone `flipper-hw` Python package. This chat and the
agents used to develop it are not required to execute the workflow. The first
reasoning backend uses the existing signed-in Codex CLI, through separate ephemeral
calls with tools disabled. Another provider can implement the same reasoning
interface. Calls may use the same model; independence means separate role contexts
and turns, not a guarantee of statistical independence.

## Responsibilities

1. The author selects readiness, observable-response, and exit bindings for the
   fixed `interactive_app_v1` policy. It cannot edit test actions, expected values,
   artifact identity, or cleanup scope.
2. A separate reviewer examines the frozen plan, proposed contract, source context,
   and policy. It does not receive the author's persuasive rationale. Rejection
   stops the workflow before USB access.
3. Python validates and freezes the approved version-2 specification, then runs it
   through the existing durable job engine. Device ownership, installation,
   assertions, required checks, cleanup, and acceptance verdicts remain code-owned.
4. A fresh evidence-review call interprets recorded observations with stable
   evidence references. It cannot promote a failed hardware verdict to PASS.

The deterministic acceptance result and overall supervisor completion are separate.
Hardware PASS does not make the complete workflow PASS if evidence review fails,
rejects the evidence, or remains unfinished.

## Run

From `hardware/`, with its environment installed, supported firmware running,
and other USB clients disconnected:

```sh
flipper-hw supervisor-create supervisor-pomodoro.objective.json \
  --supervisor-dir .local/pomodoro-supervisor
flipper-hw supervisor-run .local/pomodoro-supervisor --model gpt-5.6-sol
flipper-hw supervisor-status .local/pomodoro-supervisor
```

The sample uses the trusted, isolated public Pomodoro artifact and source already
in this repository. Its plan covers save/discard/relaunch behavior. The author
receives no prefilled acceptance contract. A five-second wait after the first
launch provides a reproducible interruption-test window; it asserts no behavior.

The runtime model is explicit and uses the existing CLI adapter. There is no API
billing fallback or silent model substitution. The development agents' model is
separate from the runtime setting. See [controller access and provider details](CONTROLLER.md).
The CLI's structured-output mechanism is documented in the
[official non-interactive guide](https://learn.chatgpt.com/docs/non-interactive-mode).

## Interruption and recovery

```sh
flipper-hw supervisor-resume .local/pomodoro-supervisor --model gpt-5.6-sol
```

Resume uses frozen input hashes, persisted role calls and approvals, and the same
bound durable job. An interrupted hardware attempt must be reconciled and cleaned
before a fresh attempt starts. Its original incomplete evidence remains retained;
recovery does not relabel it as a successful test. Completed authoring and review
are reused. Interrupted model requests remain spent calls; any retry consumes the
persisted budget. Invalid author bindings may receive one automatic correction
request with validation feedback and unchanged expectations, only when the call
budget can still cover both mandatory reviews. Provider errors and reviewer
rejection do not trigger this correction loop. Actual assertion failures do not trigger automatic changes to
expectations or retry-until-pass behavior.

This command is the restart entrypoint. The supervisor is not an operating-system
service that restarts itself after its process is killed. A service manager can
invoke resume; the supplied acceptance driver tests that invocation automatically.

## Reproduce the hardware acceptance campaign

Use a fresh evidence directory and an installed package. This command performs a
normal run, then kills its own second supervisor child during the declared wait
with the app open and automatically invokes `supervisor-resume`:

```sh
python scripts/supervisor_acceptance.py \
  --cli /path/to/venv/bin/flipper-hw \
  --objective supervisor-pomodoro.objective.json \
  --evidence-dir /tmp/pomodoro-supervisor-new \
  --codex /path/to/codex --model gpt-5.6-sol \
  --port /dev/cu.usbmodemYOUR_DEVICE
```

The driver observes the SQLite journal and controls only its child process. It
does not author contracts, approve reviews, operate USB, or perform cleanup or
recovery itself. Preserve the campaign evidence, including the job database and
any active SQLite sidecars. Do not reuse archived evidence directories for runs.

## Limits

This milestone automates coordination for an already declared plan. It does not
select arbitrary public repositories, execute untrusted source builds, repair app
code, change firmware, provide a scheduler, or visually interpret arbitrary UI
images. The evidence reviewer reasons over structured observations and references;
the deterministic pixel/file assertions supply the app-specific oracle. Human
review is still needed to choose useful objectives and trusted baselines, and to
resolve unknown device ownership, incompatible firmware, exhausted budgets, or
unsupported observations. A single successful campaign does not prove recovery
from every USB failure or power loss.
