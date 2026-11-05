# Milestone 3 implementation and acceptance plan

The standalone controller uses the existing durable job engine to execute a
bounded objective from Terminal. Codex CLI, signed in through ChatGPT, is the
first reasoning provider. The provider protocol accepts structured context and
returns a structured proposal or analysis; it owns no hardware operations.
The controller can later use another implementation of this protocol.

## Work split

- Controller builder: persistent state, frozen objective/context, budgets,
  strict append-only test proposals, durable job integration, terminal commands.
- Adapter builder: bounded Codex CLI subprocess, structured schemas, provider
  error handling, request/response evidence, disabled execution tools.
- Independent reviewer: adversarial and interruption tests, source review,
  installed-package and live evidence inspection.
- Lead: integration, physical-device operations, acceptance fixtures, docs,
  release and Git. Only the lead claims the USB device.

## First-version contract

An objective names a trusted baseline verification specification and explicitly
selected context files. Creation snapshots those inputs and builds/freezes the
app once. The model may append steps and assertions to the baseline; it cannot
modify the baseline app, cleanup paths, steps, or expected results. Full schema
validation and budgets apply before any hardware operation. The model cannot
run arbitrary shell commands, edit app source, or directly control the device.

The controller retains model-call reservations, proposals, provider errors,
job identity, and authoritative test outcomes. Recovery uses the milestone-2
job API. Analysis is labeled separately and references known evidence IDs.
A model explanation cannot replace a deterministic FAIL with PASS.

Limits cover model calls, per-call time, test actions, declared waits, attempts,
and recoveries. This version does not claim a global hard deadline for all
build and hardware operations, monetary quota enforcement, or a multi-job queue.

## Acceptance

1. Offline tests reject invalid/weakening proposals, unknown evidence references,
   corrupt inputs, exhausted budgets, concurrent control, and interrupted phases.
2. An installed wheel runs outside the checkout using the signed-in Codex CLI;
   it requires no desktop session or API key at runtime.
3. A real model proposes a valid bounded extension, and a real Flipper run
   produces independently verified assertion and cleanup receipts.
4. A deliberately wrong baseline expectation remains FAIL, including after model
   analysis. Evidence distinguishes test failure from provider/analysis failure.
5. All temporary app/data targets are absent and the loader is idle afterward.
6. Independent review checks source, offline tests, model transcripts, and live
   evidence before the release is committed and tagged.

Unplug/power-loss recovery, autonomous source repair, arbitrary-source admission,
model-generated visual grading, scheduling, and provider migration are separate
follow-on work. This release temporarily depends on Codex CLI for reasoning;
the deterministic Python verification and job layers remain independent.
