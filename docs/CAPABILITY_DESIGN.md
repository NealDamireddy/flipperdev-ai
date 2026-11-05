# Capability checks: design investigation, 2026-11-05

Status: proposed architecture, not implemented or accepted as a final specification.
Scope authorized: inspect current work, document observations, define exact checks
and parameters for interactive apps and saved settings; no repository edits.

## Orchestration and review

The host assigned three read-only agents: interactive_contract mapped interactive
checks and primitive support; settings_contract mapped save/reload semantics and
the Pomodoro example; capability_design_review independently challenged both
matrices and the prototype. Only the host used the serial connection. The
independent reviewer found no need to weaken current ownership/recovery rules.
Its main corrections are incorporated below. All proposed behavior remains a
design, not a claim of fresh application acceptance.

## Device investigation

Executed the existing flipper_hardware terminal interface with discovery, probe,
screenshot, and a final loader_info query. Exact argument arrays, working
directory, environment overrides, exit codes, and output filenames can be
reconstructed from commands.json and the adjacent receipts. No app was installed
or launched; no button was sent; no settings were changed. The screenshot uses
an RPC session, so this is an observational session rather than passive capture.

Observed one USB device, Risamipl. Probe reported Official 1.5.1-rc, clean commit
3c1fa458, API 88.2, protobuf 0.25. Both loader queries reported no application
running. Screenshot acquisition succeeded with the expected 128x64 screen.
These observations establish connectivity and capture support only.

Current device.py:133 requires clean Official 1.5.1 and pinned commit9e810dc3 for
write actions. The observed release candidate does not match. No write bypass,
firmware change, or compatibility admission was attempted. A future execution
must report BLOCKED_FIRMWARE before installing or pressing buttons unless a
separately validated firmware profile supports this device state.

Preexisting modified/untracked file hashes and Git statuses were captured in
worktree-before.json and worktree-after.json and matched exactly. This report
and capture artifacts live outside the repository. No tests were rerun or source
files edited for this investigation.

## Existing foundation and identified gaps

- capabilities.py:40 accepts optional declarations; it has no mandatory profile
  selection or template compiler. Its policies bind roles to existing case steps.
- capabilities.py:90 lifecycle accepts nonempty pixel assertions; a generic white
  pixel cannot establish app readiness. Existing app identity checks help but do
  not make a weak screen predicate meaningful.
- capabilities.py:97 response enforces a sampled expected change around one input.
  Animation or a timer can still confound the inference that input caused it.
- capabilities.py:116 settings persistence proves equal declared file bytes
  around restart, not an edit/save or application reload/use of that value.
- capabilities.py:136 derives results from receipts, which should be retained.
- runner.py:309 supplies deterministic pixel, image-region, text, and file checks.
  OCR, decoded numeric UI state, guarded routes, and polling are not implemented.
- verification.py:223 checks ownership before input; existing lease, install,
  cleanup, and durable recovery remain the enforcement path.
- controller.py:267 currently accepts raw step/assertion extensions. Replace the
  usual planning interface with template selection and parameter bindings.
- controller.py analysis checks evidence reference existence, not semantic truth
  of the model's explanation. Review conclusions must remain advisory.

The Pomodoro fixture provides examples stronger than the current generic policy:
configuration source saves on OK and discards on Back; duration fields are 1–99.
Its case observes saved bytes1a051e01 and displayed26 after reopening/relaunch.
Those are this app's facts, not generic settings defaults or serialization.

## Proposed profiles and check matrix

Profile interactive/v1 applies to interactive apps. The proposed first settings
extension is interactive.saved_settings.explicit_save/v1. Autosave and save-on-exit
need separate profiles; unknown commit semantics block classification rather than
being forced into an imagined Save action.

Harness invariants always apply: admitted firmware, exclusive connection, frozen
artifact and contract, original target absence, verified install, preserved
receipts, bounded recovery, owned-path cleanup and final idle/absence checks.
They cannot be waived by the planning or review agent.

| ID | Required procedure | Parameters and sufficient passing observation |
| --- | --- | --- |
| I1 ready | Launch owned artifact; check loader; acquire a fresh ready-state observation | ready_state, readiness oracle, startup deadline; expected app/state is observed, not merely a successful RPC |
| I2 transition | Establish before-state; deliver designated input; observe after-state while ownership remains valid | before_state, key/gesture, after_state, expected transition, deadline, static region or no-input control; accepted meaningful transition matches |
| I3 exit | Follow guarded exit route; observe loader idle | exit_route, action limit, idle deadline; exit completes without cleanup fallback being credited as test success |
| I4 relaunch | After observed idle, launch same artifact; observe expected state | relaunch_state and oracle, startup deadline; state matches explicitly accepted relaunch behavior, not an assumed reset |
| S1 edit-and-commit | Establish known A; change selected field to valid B != A; observe B; commit; leave/reopen settings; observe B | setting ID, type/domain, A source, B, edit/commit/reopen routes, value-state oracles |
| S2 restore | Exit; observe idle; relaunch; enter settings; observe B | saved B, exit/relaunch/enter routes, readback oracle; application visibly reports B after restart |
| S3 discard (conditional) | With committed B, edit to C != B; observe C; discard; reopen and observe B | accepted discard semantics, C, discard route, value oracles; C may equal A for a two-valued field |
| S4 applied (requirement-dependent) | Exercise behavior influenced by B | effect stimulus, expected effect and tolerance/timing; behavior reflects B. Mandatory when the objective claims the setting works operationally |
| S5 storage (optional corroboration) | Read declared file after commit and after restart | file path, expected bytes/hash, flush boundary; same accepted stored representation. It cannot replace S2 or S4 |

Only known applicable checks can be marked NOT_APPLICABLE, based on the accepted
contract. Unknown support is not the same as unsupported. Required check sets are
computed by fixed profile policy, not chosen for convenience by the agent.

S1/S2 are required for each selected setting. Coverage names the tested setting
IDs and values; one field or value pair does not certify all settings. Defaults,
invalid values, boundaries, corrupt-file recovery, stress and combinations are
separate checks. A known starting A may be observed rather than a product default.
A discovery observation can parameterize a plan, but execution must recheck A
before using it. If A changed, the precondition blocks rather than falsely failing
product behavior.

Test order: preflight -> I1 -> I2 -> S1 -> optionalS3 -> I3 -> I4/S2 -> requiredS4
where applicable -> final scoped cleanup. Share equivalent lifecycle actions
between checks only when the compiler records which requirements they satisfy.

## Portable parameter contract

Use serializable values and logical IDs; no Python callbacks or host paths in
semantic requirements. JSON is suitable. Proposed field groups:

- contract_version; profile_id/version; app artifact digest; firmware profile ID.
- requirements: stable ID, behavior statement, expected predicate, provenance
  reference/hash, resolution status. Explicit user intent and approved contracts
  establish requirements; implementation source supplies candidates and mechanics.
- states: ID, semantic description, deterministic observation predicate,
  predicate provenance, maximum observation age, deadline and stability policy.
- routes: ID, starting state, bounded guard/press/wait/expect operations, expected
  end state, action budget. Guard failure stops speculative input.
- transition: requirement ID, before state, one designated input, after state,
  dynamic-region exclusion or declared no-input control.
- settings: stable field ID, integer/boolean/enum type, units if relevant, known
  legal range/step or enum values, initial A/source, target B, optional discard C,
  explicit-save mode, navigation route IDs, and value observation bindings.
- optional storage and applied-effect observation bindings; declaring an applied
  requirement makes its check required even if implementation needs an extension.
- budgets and required policy bindings; final compiled plan digest.

Initial suggested bounds (design choices, not measured latency guarantees):
12 button inputs per route; 32 per scenario; 120 compiled steps; at most10 seconds
per readiness/transition/exit observation; polling every500ms with at most20
samples per observation and120 samples per scenario; cumulative declared waiting
at most120 seconds; at most2 follow-up diagnostic requests. Existing global
attempt/recovery limits remain fixed. Compilation rejects any combined plan that
exceeds a bound. Guarded polling and shared observation budgets are new work;
current fixed waits must not be described as an implemented polling guarantee.

For v1, observation predicates use existing pixel anchors, static-region equality,
and exact loader text. Frame freshness and a semantic state description are
required. No particular count of pixels proves oracle quality. Animated regions
must be excluded or a control used; if causal evidence remains ambiguous, report
INCONCLUSIVE rather than generic responsiveness PASS.

## Restricted agent interface

Allowed proposals: classify an applicable profile with evidence; infer guarded
navigation; select a valid test value within an accepted domain; bind approved
state predicates; request a permitted diagnostic; explain outcomes. The framework
computes mandatory checks, compiles templates, validates parameters, freezes the
plan, executes via durable jobs, and determines verdicts.

Ambiguity responses contain requirement_id, question, conflicting evidence,
affected checks, and needs_input status. Examples: Back saves or discards; restart
resets or restores; boundary input clamps or wraps. Source behavior alone is not
proof that a product requirement is correct. No expected result is inferred from
the observation being graded.

First diagnostic catalog: another fresh observation at a known state; bounded
loader/health query; reread a declared settings file; one bounded repeat of an
already approved route/check with a preserved new attempt. Log capture can be
added only with its known CLI/RPC capture-gap and cancellation limits documented.
A new action, oracle, expected behavior, or wider permission requires a new
validated contract revision. Review findings never alter a prior verdict.

## Results and evidence

Separate execution(COMPLETED/ERROR/INTERRUPTED), behavior(PASS/FAIL/INCONCLUSIVE/
NOT_RUN), coverage(REQUIRED/CONDITIONAL/NOT_APPLICABLE), and cleanup status.
Unresolved requirements or incompatible firmware block before execution with a
reason such as BLOCKED_EXPECTATION or BLOCKED_FIRMWARE. FAIL requires a valid
observation contradicting an accepted expectation. Acquisition failures are
ERROR; ambiguous evidence is INCONCLUSIVE. An inferred route going to an
unexpected state is initially a precondition/navigation problem, not proof of an
app defect. Successful loader idle does not establish 'no crash'.

A complete PASS requires every required check to be PASS, no unresolved required
behavior, and clean teardown. Report any individual PASS even when another check
fails, without calling the entire app verified.

Transferable bundle: schema versions; input and contract hashes; requirement and
policy IDs; agent proposal; validation decision; compiled plan and digest;
ordered action/observation receipts; raw artifact hashes; deterministic verdicts;
cleanup; advisory review. Relative artifact paths are canonical. Absolute local
executables, serial ports and original raw receipt paths remain in a separate
environment receipt. Today commands.json records those host bindings; manifest.json
provides relative artifact IDs/hashes so the capture bundle can move intact.

## Implementation sequence after design agreement

1. Versioned app contract + mandatory profile registry and explicit ambiguity state.
2. Guarded state observation/navigation and parameterized template compiler.
3. Coverage/result summaries linked to stable requirement and evidence IDs.
4. Bounded reviewer diagnostic loop through the same validator and durable jobs.
5. Positive, negative and ambiguity fixtures before physical acceptance on an
   admitted firmware profile. Do not claim the current draft already implements
   these checks merely because their names exist in a registry.

Independent final review found no material contradictions after making the all-required-checks-PASS rule explicit.
