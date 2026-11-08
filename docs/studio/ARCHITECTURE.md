# FlipperDev Studio integration contract

Updated 2026-11-07. Development orchestration belongs to Codex; deployed reasoning belongs to the configured Flipper model. Existing components are reused. The existing loopback browser/server is retained; a FastAPI/Next.js rewrite is not required to prove this workflow.

## Component boundaries

- `studio.server`: loopback HTTP UI/API, session token and Origin checks, prompt validation, frozen run configuration, subprocess lifecycle, artifact downloads.
- `studio.worker`: model planning, coding job orchestration and append-only activity; optional preauthorized hardware continuation after compilation, with no automatic cloud provisioning.
- `studio.repair`: bounded model-driven source repairs, metered inference forwarding, immutable approved acceptance contracts and per-revision device receipts. It reuses the coding agent and hardware job APIs.
- `harness.chat_endpoint`: Chat Completions protocol normalization, Qwen tool calls and provider failures. The endpoint/model are explicit run inputs; no fallback model.
- `harness.agent_loop` and `controller`: bounded model turns and source tools, controller-owned manifest/build/test, content hashes, repair diagnostics and final verification. Frontier assistance is optional and disabled by default.
- Existing `rag` and workbench tools: lexical firmware/doc/symbol retrieval with dependency context. Momentum corpus references must not override selected Official SDK declarations.
- Existing uFBT verification: pinned SDK/compiler inputs and FAP API/target validation. Momentum and Official profiles remain distinct.
- `harness.integrated`: immutable task/baseline, generated FAP handoff and hardware supervisor boundary. Build/static success is BUILT, never hardware PASS.
- Independently installed `flipper_hardware`: strict reasoning-provider proposals, independently checked acceptance bindings, durable hardware jobs, deterministic assertions, cleanup and evidence. Tuned endpoint provider performs fresh author/review/evidence calls; this is procedural separation, not independent model-family validation.

## Interfaces and records

Browser POST `/api/run/start` accepts prompt, title, firmware profile, verification profile, optional parent and explicit optional frontier assistance. Authentication uses the existing local session token; only loopback is served. A frozen inference configuration and readiness receipt accompany each new run. Existing `/api/state`, `/api/run` and `/api/download` expose progress, source, logs and integrity-checked artifacts. Events remain durable JSONL, with SSE delivery through `/api/event-stream` and polling fallback. SSE reconnection uses `Last-Event-ID` byte cursors.

Optional `hardware_verification` carries a trusted `baseline_path`, `confirm_hardware: true` and `repair_policy`. The server freezes the baseline into the job before launching the worker. `/api/events` supports durable byte cursors; `/api/report` and `/api/source-archive` return the current report and source ZIP. Successful repaired artifacts and source are selected together; original generation evidence remains retained.

The model uses `ModelTurnRequest`/`ModelTurnResponse`, strict named tool schemas and `NormalizedToolCall` receipts. Tools may edit only allowed workspace sources. The controller owns compilation and decides completion from evidence. No model-generated arbitrary host shell or model-authorized hardware action is introduced.

Hardware proposals implement `ReasoningProvider.complete(phase, context, evidence_dir, timeout) -> dict`, validated against existing phase schemas. The model proposes or interprets; deterministic code owns verdicts. `integrated.verify` accepts an explicit provider/model/base URL and hands the exact frozen artifact to the existing supervisor. API keys stay in environment variables and out of persisted configs.

## State and errors

Studio retains starting/running/passed/stopped/error/interrupted states; `passed` currently means the selected build/static or host behavior checks passed, not physical verification. Hardware integration uses PREFLIGHT/READY/DEVELOPING/DEVELOPMENT_FAILED/BUILT/VERIFYING and supervisor outcomes. Final hardware PASS requires test PASS, acceptance PASS, supervisor PASS and exact artifact-hash binding. Invalid JSON, provider failures, missing SDK, stale artifacts and failed cleanup must not become PASS. No implicit inference retry or duplicate hardware job on resume.

## Authorization and acceptance

No resources are created, started or extended during integration without cloud-spend approval. Existing live jobs are not interrupted. Hardware execution requires explicit operator authorization (the user authorized the bounded final connected-device E2E on 2026-11-07); generating a verification request or frozen handoff is safe without operating the device. Public exposure and destructive infrastructure changes require separate approval.

Tests cover protocol/schema failure, default model-only operation, endpoint readiness/config capture, tool allowlists, build provenance, artifact binding, hardware gating and API guards. Offline mocks prove orchestration only. SDK builds prove compilation only. Actual served-model traces and physical-device evidence are separate acceptance items, each labeled with its provenance and limits.

The user confirmed the current one-epoch checkpoint is the intended milestone target. Abliteration is future work; no retraining or checkpoint modification is part of this integration.
