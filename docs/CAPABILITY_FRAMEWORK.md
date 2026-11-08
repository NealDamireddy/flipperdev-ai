# Capability framework implementation

This implementation lives entirely in the independently installable `hardware/` Python project. It needs neither the root FlipperDev package nor an interactive coding harness. JSON contracts, the deterministic compiler, the durable job engine, and the replaceable reasoning-provider protocol define the boundaries.

**The firmware mismatch was resolved as of November 7, 2026; capability physical acceptance remains pending.** A fresh read-only serial probe observed clean Official 1.5.1, commit `9e810dc3`, API 88.2 and protobuf 0.25, matching the unchanged write policy. Passport was running and was left untouched. See [the current preflight review](../evidence/integration_preflight_20261107/review.md). The original capability implementation was tested with simulated devices and scripted reasoning only; its [historical gate receipt](evidence/capability_framework/hardware_gate.json) records the earlier Official 1.5.1-rc mismatch.

## Responsibilities

| Component | Fixed responsibility | Agent authority |
| --- | --- | --- |
| Contract validator | Closed schema; resolved requirements, provenance, field domain and distinguishable state predicates | Flag ambiguous expectations; cannot resolve them by guessing |
| Capability compiler | Required checks, ordering, observations, assertions, exit/relaunch and budgets | Fill only previously unbound navigation routes |
| Runner | App ownership/hash guards, input, bounded observation, assertion receipts | None |
| Durable jobs | Artifact binding, execution journal, recovery, cleanup and exclusive access | None |
| Controller | Freeze inputs, limit calls, validate navigation, invoke compiled jobs | Navigation inference and advisory evidence interpretation |

The old objective version 1 and optional coverage bindings remain compatible. They do **not** provide mandatory capability coverage. Use objective version 2 for the restricted framework.

## Required profiles

`interactive/v1` always checks owned-app readiness, one designated input transition, controlled exit to an idle loader, and relaunch into the contracted state. Readiness comes from approved app-specific static pixel anchors, with ownership checked before and after capture. Every route has an observed precondition. A navigation mismatch stops execution and is inconclusive about app correctness. A valid acquired frame contradicting an expected state is a failed assertion; acquisition or ownership errors remain execution errors.

`interactive.saved_settings.explicit_save/v1` adds one named setting with units, type, finite legal domain, and distinct A/B values. It observes A, edits to B, explicitly commits, leaves the settings screen, reopens and checks B; then exits the app, relaunches, navigates back and checks B. If discard is declared supported, it edits to C, leaves without saving, reopens and checks B. C can equal A for a boolean. An applied-effect check is mandatory when `applied_required` is true. The effect needs its own contracted observable state. These checks cover the named field and sampled values, not every setting or possible value.

Requirements include stable IDs, a statement, resolution status, and provenance evidence. `needs_input` and `source_candidate` block validation. Source behavior alone cannot establish intended product behavior. State descriptions explain what the pixel predicates mean. Static-anchor suitability must be established by the contract author; the validator cannot prove that a selected pixel means “saved” or that an app never animates.

## Offline commands

Run from `hardware/`, after installing this project and its test extra:

```sh
flipper-hw contract-validate contracts/counter.contract.json
flipper-hw contract-compile contracts/counter.contract.json --output /tmp/counter-capability.verify.json
flipper-hw validate /tmp/counter-capability.verify.json
python -m pytest tests -q
```

Compilation normalizes the app path relative to the output directory and refuses to overwrite an existing file. It validates without building or connecting. The counter contract references the bundled source fixture. `contracts/synthetic-settings.contract.json` is an offline schema/compiler example with no corresponding hardware app; it is not hardware evidence.

## Controller input and transfer to another agent host

A version 2 objective beside a contract can be:

```json
{
  "version": 2,
  "objective": "Verify the counter's contracted interactive behavior",
  "contract": "counter.contract.json",
  "context_files": [],
  "budgets": {"model_calls": 3}
}
```

A route with `actions: null` is an inference slot. The reasoning provider's `navigation` response contains only `rationale`, `routes` (ID plus short button presses/bounded waits), and `ambiguities` (requirement ID, question, evidence). Already bound routes cannot be replaced. Unknown members and attempts to modify states/assertions are rejected. Ambiguity persists as `BLOCKED_EXPECTATION`, creates no device job, and requires a revised contract/new controller rather than silently retrying semantics.

`controller-create` freezes the objective, original contract, normalized contract, selected text, and built or provided artifact. Source inputs require explicit uFBT/SDK paths as before. Hashes bind later steps to those snapshots. The fixed compiler generates the accepted plan; a canonical recomputation rejects altered steps, metadata, app identity or cleanup. Durable jobs rebind contract metadata when staging the artifact. A replacement host implements `ReasoningProvider.complete(phase, context, evidence_dir, timeout)` and returns the same JSON; it does not need direct device access.

Before physical execution, repeat device preflight and ensure the loader is idle and the selected artifact matches the supported profile. The November 7 probe confirms firmware eligibility only, not application acceptance. Offline controller creation can build/stage, but controller-run can attempt device access.

## Evidence and limits

Observation receipts retain each captured frame and match result. Reports separate execution, behavior, required coverage and cleanup. Complete capability success requires every mandatory check to pass and cleanup to finish cleanly; advisory analysis cannot change this verdict. Missing, duplicate or incompatible receipts cannot manufacture coverage.

Current fixed bounds: 12 presses per route, 32 per scenario, 120 steps, 120 observation samples, 120 seconds aggregate waits/observations. Compiled state observations use a 2-second deadline, 500 ms polling and at most four samples. The transport cannot forcibly cancel an in-flight RPC: a late frame is retained but rejected with an execution error. These are engineering limits, not measured hardware latency guarantees.

This first implementation supports static pixel predicates and explicit-save settings with a finite domain. Animation controls, OCR, autosave settings, broad randomized exploration, extra filesystem corroboration in the new contract, and agent-requested diagnostic execution are deferred. The existing post-run analysis is evidence-citing and advisory; it cannot request a new hardware experiment or waive a required check. No physical result or live-model quality claim is made by the offline tests.

The earlier investigation and proposed architecture are preserved in [CAPABILITY_DESIGN.md](CAPABILITY_DESIGN.md). This document describes the implemented scope; [the independent review](evidence/capability_framework_review.md) records acceptance and limitations.
