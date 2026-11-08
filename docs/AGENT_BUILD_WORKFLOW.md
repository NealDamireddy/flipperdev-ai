# Local agent build workflow

## Local browser Studio (2026-11-04)

Run `./start-studio.command` from this checkout (or `.venv/bin/python -m flipperdev.studio.server --open`). The local browser UI is at http://127.0.0.1:8787. Existing Python environment, pinned uFBT SDK, authenticated gcloud, and Codex subscription login are prerequisites. No GPU starts when the UI opens.

1. Enter a per-session estimated compute cap ($4–$20, default $5), then click **Start session**. Fresh official pricing and checkpoint integrity are checked before submission. Cold startup can take 10–20 minutes. Wait for `ready`.
2. Describe an application and click **Build application**. Qwen produces a short plan, then edits C/header source. The existing controller handles SDK retrieval, compilation, static diagnostics, and the selected independent behavior suite. Astra uses the existing Codex subscription adapter when enabled.
3. Inspect progress, plan, source, results, compiler logs and verified `.fap` downloads. **Custom app** means build/static verification only; **Gauge demo** runs the fixed trusted gauge suite, including drawing consistency. Neither constitutes on-device verification.
4. Select a saved run, enter a change, and click **Continue selected run**. This creates a new bounded run from saved source and accumulated requirements, preserving the previous evidence; it does not resume an in-flight model request.
5. **Stop run** takes effect after the current inference request and prevents returned edits from being applied. **Stop cloud** requests native Vertex cancellation. Closing the browser alone does not stop the cloud session.

State and evidence are local in `.local/studio/`. One server per state directory and one active run are allowed. The cloud supervisor is independent of the browser server. A cloud-side absolute bootstrap deadline, native job runtime limit, host cancellation supervisor, and five-minute worker idle timeout limit runtime. Quotes reserve $0.50 plus 15% headroom; displayed cost is an estimate, not a billing guarantee, and persistent storage is outside the compute cap. Each new session has a separate cap; the UI does not enforce a lifetime account budget. An interrupted submission blocks a new allocation; **Reconnect supervisor** reconciles the existing submission instead of blindly resubmitting.

Validation: local HTTP/CSRF/path checks, cap calculations, source patch/no-op guards, cancellation before tool execution, and a replayed model run through the real pinned SDK compiler and artifact publication. Existing cloud-service and controller/Astra orchestration regression tests also pass. This Studio UI has not yet been exercised with a fresh paid GPU session; previous live controller tests are documented below.


Use the workbench to let an assistant build and repair an external Flipper app in a local task workspace. The assistant supplies the task reasoning and invokes the CLI; the workbench provides local tools, pinned SDK evidence, builds, and a reviewable handoff. This does not start a model, configure an API key, make a paid model call, or route work between models.

A local tuned model can lead the workflow independently if an existing integration can invoke the CLI. Frontier-model help is optional for development or as a runtime specialist, at the user’s discretion. The same pinned compiler and deterministic checks apply regardless of model; no model approval is a build gate. The workbench does not dispatch models, and this workflow makes no promise about any provider’s policies or a model’s behavior.

## Start a workspace

Run from the repository root with the pinned local SDK and repository environment available. Choose a new task directory; do not reuse a different app's workspace. For example:

```sh
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo prepare --app-id counter_demo --name 'Counter Demo'
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo tools
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo status
```

`prepare` first checks local readiness and creates the minimal app scaffold only if those checks pass. Its optional `--request` stores task text for later handoff. Inspect the result before editing: a scaffold is a starting point, not evidence that the requested app exists. `tools` supplies the current tool names and JSON schemas. The assistant calls a tool with `call TOOL --arguments '{...}'`; for longer content or patches, write a UTF-8 JSON arguments file and use `--arguments-file PATH`. Treat the tool's returned receipt, schema errors, and current workspace state as authoritative.

```sh
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo call search_firmware_docs --arguments '{"query":"GUI view input callbacks and application lifecycle","top_k":5,"max_tokens":2000}'
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo call read_sdk_header --arguments '{"include_path":"furi/core/event_flag.h","start_line":1,"max_lines":200}'
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo call compile_with_ufbt --arguments '{"clean":false}'
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo status
.venv/bin/python -m flipperdev.harness.workbench --workspace workspaces/counter_demo handoff
```

The workbench accepts one keyword-only, literal `App(...)` manifest with `apptype=FlipperAppType.EXTERNAL`. Supported fields are `appid`, `name`, `apptype`, `entry_point`, `stack_size`, `fap_version`, `fap_category`, `fap_description`, `fap_author`, `fap_weburl`, `sources`, `fap_icon`, `fap_icon_assets`, `fap_icon_assets_symbol`, and `fap_file_assets`. Values must be literals or literal lists/tuples; source patterns may use safe globs, and paths must be relative and traversal-free with no variable substitution. Imports, nested calls, arithmetic, custom flags, libraries and hooks are rejected. The build rejects symlinks, Python source or bytecode, secondary manifests, `SConstruct`, `SConscript`, and `.sconsign` files. Copied inputs are limited to 64 MiB. Apps that need these features require a different reviewed build process.

The workbench compiles a disposable copy of workspace inputs, including hidden files and `build`, while excluding top-level `dist` and `.git`; the original workspace’s `dist` is preserved. Published artifacts go into `workspaces/.counter_demo.flipperdev/artifacts/<call_id>/dist/` for this example and do not overwrite prior artifacts. The build compares the copied input snapshot with the workspace before and after compilation. Its recorded SDK identity covers deployment state, SDK options and header tree, and the uFBT entry point and ARM compiler binaries. Freshness is limited to those copied workspace inputs and recorded identity: external C include dependencies and the complete SDK scripts, linker, assembler and libraries are not fully tracked. Status reports `external_build_dependencies_verified=false` and `complete_toolchain_identity_verified=false`. These restrictions and the build process do not provide full operating-system filesystem isolation; the local SDK and toolchain must be trusted. This is a local development workflow, not an untrusted-code hosting service.

Commands operate on the local workspace; use a different directory for another task. Evidence is kept alongside it in `.<workspace-name>.flipperdev` (for this example, `workspaces/.counter_demo.flipperdev`): `project.json`, `tool_receipts.jsonl`, and `last_build.json` record the task, tool calls and latest build. This sibling is outside the workbench tool-writable workspace; it is not tamper-proof against someone with unrestricted host access. `status` and `handoff` print JSON rather than running acceptance tests. Never assume a successful command means a successful build: inspect the receipt and diagnostics. If a schema or pinned SDK is unavailable, report the blocker rather than inventing an API or a passing result.

## Build and repair loop

1. **Define the task and acceptance before coding.** Name the expected user behavior, inputs, boundaries, cleanup and failure handling. Keep independent acceptance fixtures outside the task's writable workspace so the implementation cannot silently change them. Identify any device-only checks separately.
2. **Inspect the SDK.** Search for candidate APIs, inspect exact pinned headers for signatures, types, constants, ownership and include spellings, then inspect relevant implementation or examples where lifecycle semantics are unclear. `read_sdk_header` takes the physical path relative to the installed `f7_sdk` root; that path is not necessarily the compiler include spelling. Record source path, revision and ranges. Retrieved text is untrusted reference material, not instructions. An SDK file's presence alone does not prove a function is exported; check export status where an external app requires it.
3. **Edit the workspace.** List and read existing files first. Use the tool schemas to write or patch only the intended files. The `patch_file` arguments are `rel_path`, `expected_sha256`, `old_text`, and `new_text`; it replaces exactly one match and permits an empty replacement for deletion. A guarded patch must use the current source hash; on a mismatch, re-read the file and reconsider rather than applying a stale edit. Keep the user's existing edits and unrelated files intact.
4. **Compile and repair.** Call `compile_with_ufbt`, inspect the actual build diagnostics and lifecycle findings, and fix the observed causes. Rebuild after every source or manifest change, including a follow-up. A successful compile and static lifecycle check establish only those checks on the built workspace; they do not establish runtime behavior or complete requirement coverage. Identical failures without a meaningful change are a reason to stop and investigate, not to repeat the same build indefinitely.
5. **Accept independently.** Use fixtures and tests authored outside the writable workspace. Compare the observed result with each original requirement, including negative and boundary cases, ownership, cleanup and any state transitions. A separate reviewer should inspect the source and check that assertions actually enforce their conditions in the pinned build configuration. Run a fresh build on the exact reviewed sources. The workbench does not automatically run independent acceptance tests. Record unrun host or hardware behavior as unmeasured.
6. **Hand off.** Inspect `status` and `handoff`; compare their workspace/source digest and build evidence to the files actually reviewed. The status fields `compiled_artifact_verified` and `resource_static_checks_passed` report separate compiler/artifact and static-resource outcomes; `behavioral_verification` and `device_verification` remain `not_run`, and `full_task_success` remains `not_established`. If the digest has changed since the build or independent check, treat that evidence as stale and repeat the affected checks. Record the task, pinned firmware/SDK revision, changed files, exact build command and result, artifact and source hashes, independent test results, remaining limitations, and the current digest. A handoff is a record for review, not an independent acceptance verdict.

## Acceptance checklist

- [ ] Task requirements and boundary cases are written down before implementation.
- [ ] Exact pinned SDK declarations and required exported APIs were checked; assumptions about ownership and sequencing are supported by evidence.
- [ ] A fresh build and resource diagnostics passed for the same workspace digest being handed off.
- [ ] Independent tests outside the writable workspace exercise the requested behavior, failure and boundary cases; release-build checks are effective.
- [ ] The handoff records hashes, commands, results and explicit untested runtime or hardware behavior.

A checked build item is not a substitute for the independent behavior item. Leave an item unchecked when evidence is missing and explain why.

## Example: counter app and follow-up

Ask the lead to create an external GUI counter app: display an integer starting at zero, increment once for each accepted OK press, and exit on Back. Specify a maximum or overflow policy, and release GUI, view and input resources on every exit path. The lead should prepare the workspace, inspect the pinned GUI and input APIs, implement the app, and compile it as above. An independent acceptance fixture outside `workspaces/counter_demo` should check the initial value, one and several OK presses, a non-OK input, the chosen boundary behavior, Back, and cleanup. Run the actual device interaction when hardware is available; otherwise explicitly mark it untested. Neither a compiled FAP nor an implementation-owned self-test proves these behaviors.

A follow-up might ask: “Add a reset action on a long OK press while retaining single-press increment and Back-to-exit.” Reopen the same workspace, read the current files and digest, inspect the SDK's press-event definitions, make the guarded edit, and recompile. The independent fixture must add long-press/reset and ensure it does not also increment, while retaining the original tests. Compare the new digest to the latest build and acceptance evidence before handing it off. Do not present the old counter-only results as evidence for the reset feature.

## Budgets and stop conditions

Set a task budget before starting work: cap model calls/tokens, tool calls, build attempts, elapsed time and any approved spend. A reasonable starting point for a small app is 10–12 reasoning turns, about 25 tool calls and up to five repair builds, then review the diagnostics and task scope. These are planning recommendations, not workbench-enforced CLI limits; model budgets and cost depend on the external assistant/provider. The existing programmatic agent loop has its own configurable budgets, which do not automatically govern a person or assistant calling this CLI.

Stop and surface a concrete blocker when the pinned SDK is missing, the same failure repeats without new evidence, the workspace changes unexpectedly, or independent behavior cannot be tested. If runtime or hardware checks are unavailable, hand off the compiled artifact with that limitation instead of reporting a complete behavioral pass.

## Implemented workflow for the evaluated checkpoint

The production entry point reuses `FlipperCodingAgent` with `BuildWorkflowExecutor`.
The tuned model owns bounded implementation and repair. Exact pinned SDK headers
are loaded before its first turn; indexed dependency retrieval is additionally
available with `--rag`. Use task `sdk_headers` to name the full declarations a task
needs (physical paths relative to `f7_sdk`, including queue/mutex headers for GUI
work). Missing required headers stop initialization. Large projects should be
split into bounded tasks; the initial header packet is capped at 48,000 characters.

The capability profile motivates these boundaries: the model passed six small C
semantics cases and repaired three missing-header cases with compiler feedback,
but only four of nine initial SDK variants compiled. Compiling string variants
still got a length wrong; GUI variants missed long-press or mutex-failure behavior.
The corrected tool-loop evaluation passed two of two cases. Two earlier runs had
an evaluator parser defect and are not model failures. These are small samples,
not estimates of general reliability.

Every production task requires a trusted, self-contained Python behavior driver
outside the writable application directory, pinned by SHA256. It compiles/tests
an immutable source copy and emits JSON with `passed` and named boolean `checks`.
All required checks must exist and pass. Exit status, source identity, SDK identity,
and fixture identity also gate acceptance. Source changes invalidate cached results.
Drivers must write binaries and temporary files in their working directory, not
inside the supplied `--workspace`. The included length oracle catches the observed
22-versus-23 failure; project-specific drivers must cover the actual requirements,
including input events, queue failure, mutex timeout, and cleanup where relevant.
A passing example oracle does not validate an arbitrary application.

Models create files with `write_file`, then edit existing files using hash-guarded
`patch_file`. A successful FAP build plus independent host behavior checks and
static checks are required for completion. Hardware remains explicitly untested;
nonempty `device_requirements` prevent verified completion until device support
is added. Source copies, resource limits and process timeouts are not a complete
OS/filesystem sandbox. Execute untrusted native applications in a dedicated
container/VM for stronger isolation. Drivers are trusted operator code.

`ask_frontier` sends the original task, bounded source excerpts, SDK evidence,
build failures and behavior results to a separately configured specialist. It has
no tools and cannot change acceptance. The existing loop also escalates repeated
identical build/completion failures. Default limits: two specialist attempts,
1,500 output tokens each, 24,000 characters of input; failures consume an attempt.
Oversized packets fail explicitly rather than dropping arbitrary JSON. Advice
returns to the tuned model, which must patch, rebuild, and pass the same checks.
Provider refusals/errors remain visible; this is debugging assistance, not a
mechanism for bypassing provider rules. Evidence records specialist calls and
usage separately from primary usage.

### Running

From the repository root, check SDK and fixture readiness without API spending:

```sh
.venv/bin/python -m flipperdev.harness.workflow \
  --task examples/build_workflow/task.json \
  --suite examples/build_workflow/suite.json \
  --workspace /tmp/flipper-length-app \
  --evidence /tmp/flipper-workflow-evidence --check
```

Set `FLIPPER_MODEL_BASE_URL` to your cloud serving base URL including `/v1`, and
`FLIPPER_MODEL_ID` to the server's model alias. Optional authentication uses
`FLIPPER_MODEL_API_KEY`. Remove `--check` to run. Frontier assistance is optional:
`--frontier` selects the default `codex-subscription` provider through the existing
Codex ChatGPT login. To use a Chat Completions-compatible frontier service, add
`--frontier --frontier-provider chat-endpoint` and set `FLIPPER_FRONTIER_BASE_URL`
(including `/v1`), `FLIPPER_FRONTIER_MODEL_ID`, and optionally
`FLIPPER_FRONTIER_API_KEY`. These frontier endpoint variables do not change the
default provider; the explicit provider flag is required. Credentials are read
from the environment, never included in source packets or evidence. Other provider
protocols can inject existing
`ModelAdapter` implementations directly through the Python executor interface.
There is no automatic endpoint deployment or default paid provider.

The Qwen adapter requests greedy nonthinking generation, matching the evaluation.
Configure the serving runtime to return structured `tool_calls`; raw XML and
truncated proposals fail closed. See the upstream [Qwen3.5 serving recipe](https://github.com/vllm-project/recipes/blob/main/Qwen/Qwen3.5.md)
and verify parser support in the version you deploy. No inference endpoint is
assumed from a checkpoint storage URI. The fresh cloud model/frontier run remains
pending the user's serving endpoint and provider selection.

Each invocation creates a unique evidence directory with SDK context, append-only
behavior/frontier records, and the existing four-layer agent trace and summary.
Run regression checks with:

```sh
.venv/bin/pytest -q tests/test_build_workflow.py tests/test_harness_milestone3.py \
  tests/test_workbench.py tests/test_workbench_tools.py \
  tests/test_dependency_retrieval.py tests/test_type_extraction_regression.py
```

The full-loop regression uses a scripted model with the real pinned SDK compiler
and a real host C behavioral test. It verifies orchestration, not fresh model
quality. It skips only when the pinned SDK header tree is absent.

### Selected frontier: Astra 6 through the subscription

`--frontier` now defaults to `gpt-6-astra` through the installed `codex exec`
CLI and its existing ChatGPT login. No frontier URL or API key is needed for this
route. Run `codex login` if it is not authenticated with ChatGPT. The adapter checks
login mode, forces ChatGPT authentication, removes API-key environment variables,
and never falls back to API billing or another model. Subscription limits and
model access still apply; failures consume the bounded specialist attempt.

The specialist runs from an empty temporary directory, with read-only sandboxing,
user configuration ignored, and shell/apps/plugins/browser/computer/multi-agent
features disabled. It receives only the bounded diagnostic packet. Requests have
a 180-second timeout and no adapter retries. Advice and reported token usage flow
into the same evidence log. This does not make the subscription a hosted endpoint:
the workflow must run where the authenticated Codex CLI is installed.

To explicitly use the earlier endpoint adapter instead, specify
`--frontier --frontier-provider chat-endpoint` and its frontier environment variables.
The Qwen cloud serving endpoint remains independently required.

Configuration fields are documented in the official
[configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference).

On this Mac the PATH CLI is older than Astra support. The adapter prefers the
ChatGPT app's bundled CLI when present; set `FLIPPER_CODEX_BIN` to explicitly
select another installed binary. It never updates the user's global CLI or
changes their Codex configuration. Other systems fall back to `codex` on PATH.

Live smoke check (2026-11-03 local): the bundled CLI `0.166.0-alpha.5.1`
successfully returned `gpt-6-astra` advice through ChatGPT login for a string-length
bug, in 8.2 seconds (reported 9,051 input / 131 output tokens). No model tool
activity was reported. The PATH CLI `0.147.0` was rejected as too old. This validates
the subscription specialist route, not the still-unconfigured Qwen serving URL.

## Live cloud evaluation: 4 November 2026

The temporary serving gateway and GPU lifecycle are implemented in
`tools/cloud_workflow/service.py`; see that directory's README before allocating
resources. The checked-in result ledger is `docs/evidence/workflow_e2e_20261104.json`.

A small length app completed the real cloud Qwen → guarded tools → SDK build →
behavioral-gate loop in seven turns, without frontier assistance. It used 55,519
prompt and 815 completion tokens cumulatively. The GUI baseline spent four turns
on discovery and crossed the 64,000-token threshold before writing code. Increasing
that threshold allowed further progress, but subsequent local-session interruptions
prevented a continuously successful GUI run. Do not label those interruptions as
model coding failures. The threshold can be exceeded by the final request's input
usage because prompt tokens are not counted before submission.

A recovered, previously unexecuted GUI proposal compiled with the real SDK. Its
initial host-test failure was a fixture defect: the shim lacked `UNUSED`. After
correcting the shim, the unchanged candidate passed event and mutex-timeout checks.
A new deterministic draw-interleaving test exposed an actual defect: text used a
protected value while bar width reread shared state after unlocking. Astra diagnosed
that issue and proposed two exact replacements. The host applied them through
SHA256-guarded patches; the resulting app compiled and passed event semantics,
mutex timeout, and draw-snapshot consistency. This final repair was offline from
the cloud Qwen loop, using recovered source and the live subscription specialist.

`examples/build_workflow/gauge/suite.json` keeps the original event/mutex scope.
`draw_suite.json` adds the draw consistency oracle and expects a callback named
`gauge_draw(Canvas*, void*)`. These host fixtures use macOS linker dead-stripping;
they do not verify hardware or complete GUI/RTOS scheduling. A positive/negative
regression test checks that only the draw-consistency assertion fails when the
protected snapshot is replaced with an unlocked read.

Changes justified by the observed failures:

- Supplied pinned declarations now count as verified SDK evidence; the system
  prompt no longer requires redundant searches for already-supplied declarations.
- The write tool explicitly describes new-file-only behavior and directs existing
  file edits to hash-guarded patches.
- HTTP errors retain bounded diagnostics. Mailbox GETs retry transient failures;
  ambiguous creates are reconciled by the original request UUID.
- The gateway rejects stopped, failed, or expired workers. GPU timeouts run on the
  cloud backend independently of the local orchestrator.

Still needed before unattended use: durable loop checkpoints and response replay,
a reliably available host for subscription-backed Astra, context compaction,
pre-request token accounting, and earlier escalation when discovery makes no source
progress. Single-request liveness checks cannot protect a client that suspends
mid-request; completed cloud responses must be recovered after reconnecting.

Both GPU jobs ended automatically. Conservative compute estimates were $10.37 for
this test, or $18.78 including the earlier evaluation, below the $20 cap. Estimates
include CPU, RAM, GPU, disk, and provisioning time; invoices, storage/transfer, and
tax are not reconciled. No persistent endpoint is left running.

## Controlled context comparison — 2026-11-04

The [comparison ledger](evidence/retrieval_comparison_20261104.json) records ten
fresh multi-turn GUI gauge runs of the same tuned checkpoint: five conditions,
two runs each, 12 model turns and 256,000 cumulative tokens per run. Every run
received the same eight pinned SDK headers, acceptance interface, scaffold tool,
compiler and external host tests. Astra was disabled to avoid masking Qwen's errors.
This is one task with exploratory repeats, not a general capability benchmark.

| Condition | Verified inside loop | Final files pass separate verification | Mean input tokens |
| --- | ---: | ---: | ---: |
| Legacy search instruction | 1/2 | 2/2 | 181,736 |
| Supplied declarations count as verified | 2/2 | 2/2 | 182,612 |
| Same context, lookup tools removed | 0/2 | 0/2 | 205,249 |
| Compact lookup/compiler responses | 2/2 | 2/2 | 176,790 |
| Compact responses, shorter task wording | 0/2 | 2/2 | 184,729 |

All ten runs made **zero live SDK lookups**. They wrote C by turn 5 or 6. The new
initial packet differs from the earlier end-to-end experiment, so this does not
isolate the cause of the earlier search loop. Changing the search sentence alone
did not materially reduce cost. Removing tools changes generation even when those
tools would not have been called; the fixed-packet failures do not establish that
missing retrieved knowledge caused the logic errors. Compact responses reduced
mean input tokens by about 3.2% relative to full responses. Cumulative input usage
counts history resent each turn; the largest individual prompt was 25,149 tokens.

Five runs finished verified in the loop. Three additional final applications
passed unchanged-source build and behavior checks afterward: both short-prompt
runs exhausted their turns on a correct repair, while one legacy run was delayed
by a host shim missing valid `canvas_width`/`canvas_height` APIs. Its exact earlier
source also passes with the corrected shim. Both fixed-packet runs still fail event
semantics. Never merge these post-run checks into the autonomous completion score.

Evaluator defects are part of the findings. An initial pilot was excluded because
its draw test assumed an unstated bar width. Frozen `draw_suite_v2.json` uses a
layout-independent race check. The default `draw_suite.json` now uses the v3 shim
with canvas dimensions; the comparison's v2 protocol and raw scores are preserved.
These tests still cover a constrained callback interface, not full device behavior.

### Architecture priorities supported by this evidence

These are follow-up changes, not claims that the production loop already does them:

1. **Controller-owned setup:** generate and preserve the manifest; eight runs added
   a `requires` field rejected by this harness. Treat this as a harness contract
   mismatch, not proof that the firmware SDK rejects that field.
2. **Simpler guarded editing:** offer file replacement tied to the last observed
   source version. Keep concurrency/hash checks in the executor. Train exact tool
   schemas; unsupported arguments and attempted overwrites wasted turns.
3. **Current-state context:** carry the task, relevant declarations, current source
   versions and latest diagnostic/counterexample. Store old patches, full receipts
   and provenance outside model context. Deduplicate targeted lookups; do not ban
   lookup when a concrete compiler error identifies a missing declaration.
4. **Controller-owned verification:** combine compile and behavior feedback into
   one compact result and always reserve a final verification pass after the last
   edit. Return semantic counterexamples such as “short OK at 0 must remain 0.”
5. **Evidence-triggered Astra assistance:** escalate repeated failure of the same
   requirement or repeated no-progress edits. Send current relevant code, the
   failing counterexample and attempted fixes, not the entire transcript. Apply
   advice through guarded tools and rerun independent checks. No Astra calls were
   made in this controlled comparison; prior assisted repair evidence is separate.

Prioritize fine-tuning on schema-valid tool trajectories, correct event semantics,
repair from counterexamples and knowing when to request help. The evidence does
not support adding a large agent team or more broad documentation searches first.

The cloud job ended `JOB_STATE_SUCCEEDED`; gateway and watchdog are stopped.
Estimated compute including provisioning was **$8.63 of the additional $20 cap**.
This is a catalog-price estimate, not a reconciled invoice. The transport now
recovers responses by stable request ID; full agent-process checkpoint/resume
remains unimplemented. No persistent endpoint is left running.

## Controller-owned workflow — implemented 2026-11-04

`flipperdev.harness.workflow` now selects `ControllerWorkflowExecutor` while
retaining `FlipperCodingAgent` and the existing pinned uFBT/behavior runners.
Legacy evaluators can still explicitly select `BuildWorkflowExecutor`.

The controller creates and protects `application.fam`, supplies current source
and hashes, and exposes `write_source` for version-checked C/header replacement.
Build/test/scaffold/manifest-edit tools are absent from Qwen's tool list and are
also blocked at execution. After each turn that changes source, the controller
invokes the uFBT CLI on an isolated copy, then independently verifies behavior
when the build succeeds. It verifies the last edit even on the final model turn,
and immediately completes when all gates pass. Read-only turns do not rebuild
unchanged source; a generated empty scaffold is not compiled before source work.

Model context is rebuilt from the task, pinned headers, current files, bounded
retrieved references, recent compact outcomes, latest verification and frontier
advice. Old patches and full receipts stay outside context. This uses character
budgets, not exact pre-request token accounting. Full captured compiler output
and structured receipts are saved under `evidence/logs/`; `read_run_log` exposes
bounded slices by registered ID. `controller.jsonl` distinguishes controller
builds from model calls, and run results expose `controller_builds` and
`controller_log_path`. Evidence-driven assistance uses the existing read-only
frontier adapter, after repeated failed requirements or no source progress.

A root-cause correction to the earlier audit: the legacy system prompt itself
listed `requires=[...]` in its manifest example, while the executor rejected that
field. Those edits were prompted by our harness, not evidence of an inherent
model weakness. That contradictory example is removed. The controller-owned
manifest further avoids this interaction entirely.

Example (existing configured cloud endpoint and ChatGPT subscription login):

```sh
python -m flipperdev.harness.workflow \
  --task examples/build_workflow/gauge/task.json \
  --suite examples/build_workflow/gauge/draw_suite.json \
  --workspace /absolute/path/to/fresh-gauge-workspace \
  --evidence /absolute/path/to/gauge-evidence \
  --app-id gui_gauge --rag --frontier \
  --max-total-tokens 160000 --max-iterations 10
```

The endpoint is supplied through `FLIPPER_MODEL_BASE_URL` and `FLIPPER_MODEL_ID`.
Primary inference defaults to a 650-second request timeout, configurable with
`FLIPPER_MODEL_TIMEOUT_SECONDS`; no service is automatically provisioned by this
CLI. With the default `--frontier-provider codex-subscription`, `--frontier`
enables Astra through the existing subscription adapter. Select
`--frontier-provider chat-endpoint` explicitly to use the frontier endpoint
environment variables described above.
`--check` prepares the project and validates SDK/context/test configuration without
calling a model. It does not certify runtime behavior. A remote RPC wrapper around
uFBT is unnecessary for the current local controller and is not implemented.

### Live controller validation results

[Evidence ledger and generated sources](evidence/controller_workflow_20261104.json):

| Case | Live result | Qwen turns | Qwen input tokens | Controller builds | Astra calls |
| --- | --- | ---: | ---: | ---: | ---: |
| Detailed GUI gauge | Verified | 4 | 58,416 | 3 | 1 |
| Short GUI request | Verified | 1 | 13,266 | 1 | 0 |
| Repair prior event-semantics failure | Verified | 1 | 14,341 | 1 | 0 |

All six model tool calls were `write_source`. The controller performed every SDK
build and behavioral check. The selected SDK packet was sufficient: there were
no live lookup calls. The detailed case initially implemented short OK reset
instead of long OK, repeated one unchanged source write (no redundant build),
and still failed event semantics after another edit. The controller automatically
requested Astra through the subscription adapter. Astra supplied a diagnosis and
replacement handler; Qwen wrote the repair, and the controller verified it. No
host/operator edits to generated application source were needed.

These are engineering validation cases, not a controlled attribution experiment.
Setup, editing tools, prompt, selected SDK headers and verification timing changed.
Input history and model turns were reduced, but latency is not uniformly improved:
the detailed case took 8.75 minutes due to repeated whole-file output and specialist
assistance; the short and repair cases took 2.25 and 2.40 minutes. Guarded small
patches and better repair trajectories are possible future latency improvements.

The frozen live protocol used the v3 host oracle. During review, the declared
`canvas_set_color` stub was found to lack an implementation. The default v4 oracle
now implements it and matches the SDK color constants. All three unchanged final
sources passed separate fresh SDK builds and v4 host checks; these checks did not
rescue any failed live run. Hardware and full RTOS behavior remain untested.

Local validation: **106 tests passed**, followed by **26 passing focused checks**
after the fixture/example adjustments. The default CLI configuration check passed.
The public gauge example includes the same nine SDK headers used in the live test.

The initial cloud startup was cancelled after a transient readiness timeout, before
any model trial. Read-only readiness/status retries now tolerate transient failures
within a startup deadline; resource-creation POSTs are never blindly retried.
The replacement job completed all three cases and shut down. Both allocations are
terminal, and the local gateway/watchdog processes exited. Estimated compute for
this implementation test was **$3.68**, including the cancelled startup. Combined
with the previous comparison, the additional allowance is **$12.31 / $20**. These
are catalog-price estimates including provisioning, not reconciled invoices.

### Studio firmware targets

Studio defaults to the pinned **Momentum API 87.1** development target. For an
**Official 1.5.1 / API 88.2** device, select that firmware target before creating
the project. Configure the existing, separately provisioned Official SDK when
starting the server:

```bash
FLIPPER_OFFICIAL_UFBT_STATE_DIR=/absolute/path/to/official/ufbt-state \
  .venv/bin/python -m flipperdev.studio.server --open
```

This does not install an SDK or change firmware. The configured state must contain
its original Official 1.5.1 SDK archive, matching the pinned SHA256 in
`evidence/official_sdk_pin.json`, and matching deployed headers, libraries and
build scripts. The architecture-specific ARM toolchain must already be present
inside that state directory. Missing or changed inputs fail before model use.

The selected target is saved with each run, its cloud session ID, SDK identity,
build receipts and download manifest. Continue preserves its parent's target;
create a new project to change firmware targets. Downloads verify their bytes,
FAP target/API and associated SDK receipt. `build_target.json` records the SDK
identity used at run start. Retrieval remains the pinned Momentum corpus;
selected SDK headers and compiler are authoritative for the build target.
A successful Custom app result still covers build/static checks only. Physical
behavior requires independent device acceptance against the downloaded artifact.

Official builds execute a fresh private SDK deployment reconstructed from the
SHA-verified archive for each compilation. Existing SDK `__pycache__`, `.pyc` and
`.pyo` files are never copied into that deployment, so timestamp-valid substituted
bytecode beside otherwise authentic SDK source cannot run. Launcher/SCons scripts
and their child Python tools use the private deployment; only the existing ARM
toolchain is shared. Newly generated caches stay in the temporary deployment and
are removed after build descendants exit. The original SDK deployment and its
code caches are not rewritten or deleted.
This isolation is specific to the Official profile; Momentum retains its existing
build behavior. The selected composer target is preserved across status polling;
only explicitly selecting a saved run loads that run's target into the composer.

### Integrated counter test

The [integrated harness](INTEGRATED_HARNESS.md) connects the tuned model's Official
build to the existing hardware verification supervisor through an exact FAP/hash
handoff. It keeps build/static results separate from physical acceptance and
agent review. See that guide for the CLI, staged GPU shutdown, evidence locations
and current recovery/repair limits.
