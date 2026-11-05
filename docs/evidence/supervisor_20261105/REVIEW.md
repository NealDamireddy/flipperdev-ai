# Independent standalone supervisor review

Reviewed November 5, 2026. The reviewer owns this report and
`hardware/tests/test_supervisor_independent.py`, and did not modify production
code, operate USB, invoke a live model, or perform Git mutations.

## Offline evidence

Independent adversarial execution: **19 tests passed in 1.11 seconds**. The
suite uses the real supervisor, role validators, durable job engine, verifier,
and recovery engine. Providers are deterministic test doubles; the simulated
devices produce actual PNG captures and, for abrupt process death, retain
filesystem-backed device state across subprocesses.

The tests establish:

- One supervisor call performs authoring, contract review, execution, and evidence
  review; original source files can be changed or deleted after freezing.
- Author responses cannot replace the baseline. Invalid acceptance bindings,
  contract rejection, and invented review citations stop before any device claim.
- Evidence rejection or invalid citations prevent supervisor PASS while preserving
  the separate deterministic hardware acceptance result. A corrected evidence
  call can resume without repeating hardware work.
- Model approval cannot promote actual failed behavior to PASS.
- Changed frozen baseline or approved specification stops progression before
  device execution. Terminal resume makes no additional model or device calls.
- SIGKILL during authoring, immediately after durable job creation, after app
  launch, and during evidence review can resume without duplicate jobs or
  unnecessary contract-author/reviewer calls.
- Hardware interruption retains the first attempt as INTERRUPTED with acceptance
  INCOMPLETE. Recovery cleans it, then a distinct second attempt earns PASS.
- Interrupted model calls retain their spent budget. After an interrupted author
  call with a three-call total limit, the remaining two calls cannot cover a new
  author plus both mandatory reviews, so progression stops before USB. Repeated
  resume does not refund that call.
- An invalid author binding receives bounded automatic validation feedback and
  can be corrected by a second call without changing baseline actions or expected
  values. A persistently invalid author stops after two spent calls. The reviewer
  receives neither the author rationale nor validation feedback.
- Provider failures do not trigger automatic retries; a simulated quota error
  spends one call and stops before USB.

Production-source inspection confirms that role contexts and responses are
persisted with hashes, approved contracts are validated against the immutable
baseline, and the durable job is bound to the approved spec, artifact, and
attempt/recovery limits. Required checks and the job verdict remain authoritative.

## External acceptance driver

`scripts/supervisor_acceptance.py` starts only the public installed CLI, observes
its SQLite journal, kills its own supervisor subprocess after the declared
`supervisor_recovery_window` wait is committed STARTED, then invokes the public
resume command. It does not author or approve contracts, operate USB, edit
receipts, or implement recovery. This is an interruption during a known no-wire
wait with the app open, not a test of power loss or arbitrary byte-stream cuts.

## Live evidence

The completed `campaign-final` supports end-to-end normal execution and abrupt
process-interruption recovery on the physical Pomodoro fixture, without the host
advancing individual workflow phases. Its seven public CLI invocations returned
`0, 0, 0, 0, -9, 0, 0`: normal create/run/status, interrupted create/run, resume,
and final status. The driver recorded the committed wait barrier and SIGKILL.

Both completed attempts independently verify **49 successful steps, 16 passing
assertions, and all eight required acceptance checks PASS**. The normal workflow
and resumed workflow both reached supervisor PASS after their evidence reviewers
approved. In each mode there were exactly three completed model roles, in order:
contract author, contract reviewer, evidence reviewer. The six Codex CLI audit
records have six distinct thread IDs, successful return codes, recorded usage,
and only agent-message item events. They record the explicitly selected
`gpt-5.6-sol` runtime model and ephemeral, tool-disabled configuration. No fake
provider was injected through these CLI invocations. The contract reviewer context
excludes the author rationale and validation feedback.

I independently checked:

- The installed 0.8.0 wheel SHA-256
  `32c479e2b30bb141b10d1b877c203e3b9cf250cab262a1ae14721a03b4610c44`
  and byte-for-byte equality of all **21 Python modules** with source commit
  `f78f7ca9`. Frozen objective, plan, selected source text, app, role-context,
  role-response, and approved-spec hashes match their journals. Removing only
  version 2 and acceptance from each approved spec reproduces the exact frozen
  version-1 baseline; no app actions or expected values changed.
- **177 artifact hashes per completed attempt**, **38 recovery artifact hashes**,
  and **7 final-probe artifact hashes**: 399 retained artifacts in total.
- **Seven raw framebuffer/PNG pairs per completed attempt**, decoded independently
  from the raw bytes; **42 expected pixel values** and **two full-screen region
  comparisons** per attempt. All four settings-file reads in each attempt are
  exactly `1a051e01`. The final unsaved 26-to-25 display edit is therefore
  discarded while the saved 26-minute configuration survives.
- Actual required readiness/response/exit intervals: approximately
  **2413/1108/2754 ms** in the normal attempt and **2401/1113/2734 ms** after
  recovery, below the authored **5000/3000/5000 ms** deadlines.
- Controlled exit uses three owned Back inputs, then observes idle. Teardown
  removes the declared settings file and empty data directory, verifies the
  fixture root absent, verifies the installed FAP before removing it, and proves
  the app absent. Both final attempts release their connections without errors.
- The same hardware UID `7B99520127E18000` and pinned clean Official
  **1.5.1 / 9e810dc3**, API 88.2 / protobuf 0.25, remain recorded. The independent
  final probe reports an idle loader and a released connection.

The interrupted job journal retains exactly one original attempt, one recovery,
and one fresh attempt. Attempt 1 is **INTERRUPTED**, with test verdict **NOT_RUN**
and embedded acceptance verdict **INCOMPLETE**; it was never upgraded to PASS.
Recovery 1 is **CLEAN**, closes the owned app with two Back actions, and removes
the test namespace and FAP. Attempt 2 independently earns PASS. Completed
authoring and contract review are reused; no additional role calls are spent
while reconciling the hardware interruption.

The initial retained `campaign` is intentionally not a successful acceptance run.
Its author included a before-observation assertion in the after-response binding,
so deterministic validation stopped before any job creation or USB access.
The implementation then clarified the prompt and added bounded automatic
validation-feedback retry, covered by the independent tests above. The final
campaign used fresh model-generated responses; no response or expected value was
manually edited. The final live campaign needed no author retry.

No unresolved correctness discrepancy was found in this review scope. The full
host-recorded offline suite reports **448 passing tests**; the independent tests
above were also executed separately by this reviewer.

## Limits

The supervisor starts with a trusted test plan containing deterministic expected
values and scoped paths. It authors required-check bindings, rather than inventing
an entire test oracle or modifying application code. Separate model calls provide
independent role sessions but do not establish statistical independence between
models. Structured evidence review does not mean the runtime model independently
opened screenshot files. The host's evidence audit must distinguish actual model
calls from offline doubles and verify the retained image/file receipts directly.
