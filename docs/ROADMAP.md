# Standalone hardware verification system

The product is a locally runnable testing system. Public Flipper apps are test
subjects and regression fixtures. Codex and development subagents help build it;
they are not runtime dependencies. The existing Python package and USB backend
remain the base, with both text CLI and protobuf RPC used behind its terminal
interface. Screenshots and button control currently require RPC.

## Stage 1 — declarative verification core (complete in v0.4.0)

One command accepts a versioned test specification and performs full preflight,
optional local compilation, device claim, verified installation, actions and
assertions, evidence capture, and scoped teardown. A separate validation command
checks the specification without claiming the device or running the build.

The contract separates executable actions from expected behavior. Assertions can
inspect textual output, exact saved bytes and hashes, pixels, and equality of
screen regions against earlier captures. Successful commands alone are not a
passing test. A model is not required to execute or grade these checks.

Acceptance:

- Invalid late steps fail before build/device mutation.
- Existing installations and data namespaces are not overwritten.
- Test outcomes distinguish PASS, FAIL, ERROR, and OBSERVATION; cleanup errors
  retain the original test verdict and prevent overall success.
- Artifact/source provenance, raw traffic, assertion observations, and cleanup
  receipts are written to an evidence directory with a human-readable summary.
- A source-built counter and pinned public Pomodoro app run through the same
  command. A deliberately wrong expectation fails and still cleans up.
- An installed wheel runs from a normal terminal outside the source directory,
  without Codex, a model endpoint, or ChatGPT credentials.

This stage does not autonomously discover application requirements, interpret
arbitrary screens, repair applications, or guarantee recovery after every
disconnect. Local source builds execute trusted application/toolchain code;
build sandboxing is a later hardening task.

[Milestone acceptance and evidence](../evidence/STANDALONE_ACCEPTANCE.md) records
the installed-wheel proof, two positive hardware cases, and deliberate failure.

## Stage 2 — durable jobs and recovery (core complete in v0.5.0)

The [job CLI](JOBS.md) freezes a specification and FAP, journals attempts and
recovery in SQLite, binds work to a device UID, and limits attempts and cleanup
inputs across process death. A recovered job starts a whole new attempt while
retaining the original evidence and verdict. Per-job and serial leases prevent
concurrent mutation. Recovery refuses ambiguous ownership or unexpected bytes.

Acceptance on the physical Flipper covers SIGKILL during a partial upload,
while Pomodoro is running with saved settings, and after app removal before its
completion checkpoint. Fresh installed-wheel processes recovered all three and
passed the unchanged test assertions. A final independent connection found the
loader idle and every temporary target absent. Offline subprocess tests also
cover interrupted recovery, journal failures, budgets, changed identities,
foreign apps, and undeclared data.

[Milestone acceptance](../evidence/DURABLE_ACCEPTANCE.md) and the
[independent review](../evidence/durable_independent_review.md) retain the actual
results, including one premature device-busy attempt. These tests cover process
termination with the host and device powered; they do not establish recovery
from USB removal, power loss, or filesystem damage.

Follow-on operational work remains: a multi-job queue/device scheduler, CI and
optional self-hosted hardware runs, repeated stress suites, and diagnosis of the
previous intermittent CLI log-cancellation timeout. Build isolation and source
admission are required before running arbitrary downloaded code. The current
core executes explicitly selected trusted builds and does not provide those
broader operational features.

## Stage 3 — standalone agent controller (bounded core in v0.6.0)

The [controller](CONTROLLER.md) accepts a natural-language objective, a required
verification baseline, and explicitly selected source/evidence text. It freezes
those inputs, obtains an append-only proposal, validates the complete case and
budgets, executes a durable job, and obtains an evidence-referenced analysis.
The Python controller owns persistent state and execution. It runs from Terminal
without a desktop conversation.

The temporary reasoning backend uses Codex CLI with the user's ChatGPT login.
A small provider protocol separates structured model requests from hardware
operations so another hosted or local model can replace it. The shipped adapter
uses isolated working directories, explicit tool restrictions, structured output,
bounded subprocesses, and fail-closed event validation. It has no API billing
fallback. Model availability is explicit and recorded per call.

Baseline actions, expected values, app and cleanup scope cannot be rewritten by
the model. Deterministic verdicts stay authoritative; model findings cite known
evidence IDs and remain advisory. Controller resumes preserve spent calls and
bind to the existing durable job instead of silently starting over.

Acceptance uses an installed wheel outside the checkout: the model adds a
source-grounded Counter test, the Flipper passes the resulting checks, and a
separate deliberately incorrect baseline remains FAIL through analysis. The
[independent review](../evidence/controller_independent_review.md) checks source,
crash/adversarial tests, model evidence, raw artifacts, and cleanup. Details and
runtime limitations are in [acceptance](../evidence/CONTROLLER_ACCEPTANCE.md).

This is a bounded controller, not an unrestricted investigative agent. The user
still supplies the baseline contract and selected context; autonomous source
repair, exploratory multi-run planning, screenshot interpretation, scheduling,
and alternative provider implementations remain follow-on work. Limits are
per-call and per-operation plus declared actions/waits, not a global deadline or
a monetary account quota. A killed parent can leave a dispatched reasoning call
briefly running, but its reservation remains spent and it owns no hardware lease.

## Stage 4 — comprehensive coverage

Expand application discovery, native state oracles, screen interpretation,
fault injection, firmware/device capability profiles, peripheral fixtures,
long-duration stress testing, and regression comparison. Distinguish tested
behaviors from unsupported or unobserved properties in every report.

Add each capability only with an acceptance fixture that demonstrates both its
success and its ability to detect a real failure. Model-generated visual
judgments remain separately labeled from deterministic hardware assertions.

## Architecture

```text
Human or independent agent controller
                  |
          versioned test specification
                  |
        validator + lifecycle executor
          /          |           \
    build adapter  assertion      evidence + job state
                   engine
                  |
        exclusive device backend
           text CLI + USB RPC
                  |
             Flipper hardware
```

The first release supports the already observed Official 1.5.1/API 88.2 device
profile. Broader compatibility is added through tested profiles, not assumed.
