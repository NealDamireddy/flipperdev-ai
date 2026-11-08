# FlipperDev Studio acceptance evidence audit

Audited 2026-11-07 America/New_York (2026-11-08 UTC). Audit thread:
`01a1b8dc-376b-7e33-8f32-0dc388cdb516`. This is a read-only code/evidence
review plus offline verification. No inference request, cloud change, SDK build,
or physical device operation was performed by this audit.

The integrated components are present and both offline suites pass. Retained
execution records demonstrate tuned-model source generation, compiler-driven
repair and real device verification of a frozen counter plan. They do **not**
demonstrate a complete live workflow in which the tuned model also performs the
hardware reasoning phases. The currently recorded inference session is stopped.

## Acceptance matrix

| User criterion | Evidence and result | Remaining limit |
| --- | --- | --- |
| Reuse existing components | [Architecture](ARCHITECTURE.md), `studio.worker`, `harness.integrated`, `ControllerWorkflowExecutor`, existing RAG and separate hardware package form the integration. | Browser uses the existing loopback Python server/static UI; it is not a FastAPI/Next.js implementation. |
| Fine-tuned checkpoint accessible through working inference | [Inference audit](../evidence/studio_inference_20261107.json) records checkpoint manifest hash `acacfd82f470ea5e21753175dfbf856efebf3129ef83a3012342a77682feae32`, a ready vLLM gateway, HTTP 200 tool-call receipts and readable pinned checkpoint objects. | The same audit's follow-up records cancelled cloud job/stopped gateway and connection refusal. Availability was demonstrated historically; there is no current permanent service. Restart requires a newly approved billable session. |
| Fine-tuned abliterated model identity | The inference audit identifies a one-epoch SFT checkpoint, with configuration architecture `Qwen3_5ForConditionalGeneration`. | Abliteration is unverified. The audit records a prior parent-reported user acceptance of SFT, but that is not technical proof of abliteration. Training branding differs from the served config, so use the pinned byte/config identity. |
| Custom model-driven execution loop | [Live trace summary](../../.local/integrated-live-20261107/development/trace_summary.json): `flipper-tuned`, `COMPLETED_VERIFIED`, four iterations, five source tools, four controller builds, three repair iterations, zero frontier calls/tokens. | Demonstrates one bounded counter task; not a general quality benchmark or unattended production reliability claim. |
| RAG/symbol/dependency context tools integrated | Existing `HarnessToolExecutor` exposes symbol and firmware-doc tools; the controller uses these existing interfaces. Actual local smoke calls below succeeded against the retained index. | The retained live counter trace contains only write/patch tools and zero retrieved chunk IDs. It used supplied SDK context; model-chosen RAG use in that live run is not demonstrated. Corpus is pinned Momentum/Official backfill; the selected Official SDK remains authoritative. |
| uFBT compilation integrated | Retained [build-4 receipt](../../.local/integrated-live-20261107/development/logs/build-4.json), [SDK receipt](../../.local/integrated-live-20261107/sdk.json), trace and artifact metadata report successful real compilation for Official API 88.2/f7, with zero compiler errors/warnings. | This audit rehashed retained artifacts, but did not rebuild them. Build/static success does not establish behavior. |
| Hardware verification integrated | [Hardware report](../../.local/integrated-live-20261107/supervisor/job/attempts/0001/report.json) and [summary](../../.local/integrated-live-20261107/supervisor/job/attempts/0001/summary.md) record 16 passed assertions, zero fail/error/skipped, installation, loader observations, input RPCs, framebuffer captures, cleanup and released connection. | Frozen-plan hardware coverage only. This audit inspected recorded structured/raw-artifact metadata, not a new live device session. |
| Tuned model owns deployed reasoning | Current Studio defaults omit Codex assistance; integrated verifier defaults to `chat-endpoint` / `flipper-tuned`; `ChatEndpointProvider` validates phase-specific JSON with no fallback. Offline tests exercise this route and failure handling. | Retained hardware author/review/evidence [audit 1](../../.local/integrated-live-20261107/supervisor/model-001/audit.json), [audit 2](../../.local/integrated-live-20261107/supervisor/model-002/audit.json), [audit 3](../../.local/integrated-live-20261107/supervisor/model-003/audit.json) explicitly used `codex_cli` / `gpt-6.1-sol`. A live tuned-provider hardware run remains required to demonstrate full runtime independence. |
| Natural-language prompt submission | Browser composer calls authenticated `/api/run/start`; server freezes prompt, target and inference settings; worker plans and runs the model loop. Offline HTTP tests cover starting without Studio-owned cloud, missing/wrong model, token/origin/host guards, frozen configuration and invalid inputs. | The retained live execution came through the integrated CLI; a real browser prompt-to-artifact-to-device run using the final tuned verifier is not established by these records. |
| Actual end-to-end execution | [Integrated status](../../.local/integrated-live-20261107/status.json), [trace](../../.local/integrated-live-20261107/development/trace.jsonl), [handoff](../../.local/integrated-live-20261107/handoff.json), hardware report and model audits form a retained executed chain. | Actual chain used tuned coding plus Codex hardware reasoning; the new complete tuned-only chain has offline verification only. |
| Tests and limits documented | Commands/results and concrete limitations are recorded below. | Offline tests use mocked endpoints/transports and do not replace new model/device evidence. |

## Independent offline checks

Executed from the existing environments, without installs or provisioning:

| Command | Actual outcome |
| --- | --- |
| Root `make test-offline` | `320 passed, 75 deselected in 12.50s` |
| `hardware/` `make test-offline` | `529 passed in 24.53s` |

These results reflect the working tree at audit time. Other agents are making
disjoint changes; the lead should run final integration checks after their work.
Root deselections are the corpus, SDK and generated-artifact prerequisite
selection, not failed tests. Hardware suite uses fake transport/model fixtures.

An additional local smoke check instantiated `HarnessToolExecutor` with
`use_dense_rag=False` in a temporary workspace and executed only retrieval tools:

| Tool/query | Actual outcome |
| --- | --- |
| `search_api_symbols`, `view_port_draw_callback_set`, top 3 | Success; three chunks; expected exact symbol and callback type; revision `momentum@d3f89dfe2ef6`. |
| `search_firmware_docs`, `view_port_draw_callback_set GUI viewport input callback`, top 5, 2000-token budget | Success; seven chunks after `sdk_dependencies_v1` expansion; 667 tokens; revisions `momentum@d3f89dfe2ef6`, `ofw@66613d2b46e4`. |

No embedding model, network query or inference service was called by this smoke
check. It establishes local retrieval/symbol/dependency-tool execution, not
relevance across all development tasks.

Rehashed the retained build artifact and `handoff/app.fap`; both are 2792 bytes
and have SHA-256
`5157fa88248d061e6016f596c56ab2c3fcb7a256439f0c344f2e997c89129681`,
matching the supervisor job binding and recorded installed-artifact hash.

## Concrete coverage gaps and resume conditions

1. **Inference is currently unavailable according to the latest recorded
   inspection.** Prepare/reuse a pinned session configuration and obtain the
   user's approval before starting billable GPU service. Health/model advertising
   alone will not establish generation or schema compatibility.
2. **Live tuned-only hardware reasoning remains untested.** With an approved
   inference session, first exercise the configured provider's strict
   `contract_author`, `contract_review` and `evidence_review` protocol. A physical
   workflow additionally requires explicit device authorization and must retain
   provider/model receipts, immutable artifact binding and cleanup evidence.
3. **Full natural-language requirement compliance is not demonstrated.** The
   retained task explicitly requests a nonblocking input callback, while the
   generated [source](../../.local/integrated-live-20261107/workspace/main.c)
   calls `furi_mutex_acquire(app->mutex, FuriWaitForever)` in `counter_input` for
   OK and Back. This can block and violates that requirement. Pixel/lifecycle
   checks do not prove nonblocking semantics, allocation-failure behavior,
   absence of leaks or handling of every excluded event type. The current
   integrated status correctly reports `full_request_verification:
   NOT_ESTABLISHED`. Preserve this retained run as evidence rather than silently
   editing its source and implying the original artifact satisfied the prompt.
4. **Browser-to-tuned-only-device acceptance and model-selected retrieval need
   live evidence.** The HTTP route and retrieval tools pass offline checks, but
   the retained counter chain did not select retrieval calls or use the browser
   entry point. Use a focused task requiring a declaration not pre-supplied in
   SDK context and retain the actual retrieval receipt.
5. **Checkpoint and deployment limits remain explicit.** The retained endpoint
   is a temporary IAM-backed GCS-mailbox service, not permanent hosting.
   Abliteration is unverified. The same model in separate fresh hardware phases
   gives procedural separation, not independent model-family validation.

No new cloud or hardware authorization is inferred from this audit. Remaining
evidence work must use the project's existing explicit approval boundaries.
