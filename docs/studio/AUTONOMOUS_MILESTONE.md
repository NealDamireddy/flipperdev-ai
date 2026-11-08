# Autonomous Studio milestone

This milestone extends the existing local Studio, coding controller, firmware retrieval tools, uFBT environment and hardware supervisor. It does not replace Qwen with Codex, alter checkpoint weights, or provision inference automatically.

## Preserved baseline

The November 7 counter run remains unchanged under `evidence/integrated_counter_20261107/` and `.local/integrated-live-20261107/`. Its observed 42 steps, 16 passing assertions and 8 passing mandatory checks remain valid evidence for that frozen hardware plan. Its nonblocking input requirement was not established. The new regression tests check the retained receipt hashes; new static rules reject the two indefinite mutex waits in its source without rewriting its historical result.

The prior hardware reasoning used Codex. That run does not demonstrate the new tuned-only hardware reasoning path, automatic hardware repair, or model-selected retrieval. Those capabilities must be distinguished from deterministic orchestration tests.

## Source diagnostics

`FZ_CB_001` rejects known blocking SDK waits, delays and unverified timeout expressions in input callbacks and directly reachable workspace helpers. `FZ_CB_002` rejects unresolved registered input callbacks. A zero timeout is required for the checked queue/mutex operations. Compiler success cannot bypass these diagnostics through the normal agent completion gate.

The demonstrated root cause was missing static enforcement for input callbacks. The old analyzer covered draw-callback delays. Evidence is insufficient to attribute the generated architecture to poor retrieval alone. Static absence of known blocking calls does not prove absence of busy loops, dynamic calls, external helper blocking, or all timing defects; reports must retain that limitation.

## Inference and compute

Read-only inspection during this milestone confirmed the prior Vertex job is `JOB_STATE_CANCELLED` and all 29 pinned checkpoint objects remain unchanged. The checkpoint manifest hash is `acacfd82f470ea5e21753175dfbf856efebf3129ef83a3012342a77682feae32`. No weights were downloaded or changed. The current checkpoint is the accepted one-epoch SFT model; abliteration is deferred.

Existing shutdown controls include the Vertex scheduling timeout, disabled retries, a bootstrap process deadline, worker deadline and idle expiration, and host cancellation supervision. A host supervisor exception after submission can require reconciliation; the Vertex timeout remains the backstop. Estimated elapsed-time compute budgets are not enforceable billing limits, and storage charges are outside them.

Fresh live inference requires a separately approved compute session. The previous session's approximately $2.76 estimate is historical evidence, not a quote for this milestone.

## Validation provenance

Initial checks before integration: 335 development offline tests and 529 hardware offline tests passed. A replayed model also compiled through the real Official 1.5.1 SDK and created a real supervisor contract without operating the device. Final counts and scenario coverage are recorded below after integration.

Browser automation was unavailable (`browser access host is unavailable`). HTTP and JavaScript tests can establish API/DOM behavior, but no rendered visual acceptance is claimed.

## Delivered workflow and remaining limits

The existing loopback Studio is running at `http://127.0.0.1:8791` for this session. The launch command in [RUNBOOK.md](RUNBOOK.md) starts it again with the desired persistent state directory. Server startup does not provision compute. The inference service is currently stopped, so a new generation request needs an existing configured endpoint or an approved cloud session.

Submission with a matching trusted baseline and device authorization now continues from the Qwen coding controller into hardware verification and bounded repair. SSE and polling reconnect to durable events. Source archives, compiler diagnostics, JSON reports and hash-checked FAP downloads use the successful repaired revision. The physical-device lease is exclusive across Studio jobs/processes. Failures, cancellations and incomplete verification are visibly distinct from a passing build.

Hardware tests require a matching trusted baseline supplied at submission or after compilation. Arbitrary natural-language prompts do not automatically produce a trustworthy hardware oracle. Jobs without one remain compilation/static-only. Only actual failed assertions with clean transport and cleanup admit source repair; operational failures require recovery. The first supervisor approves the contract independently of the coding transcript. Subsequent attempts execute that frozen contract deterministically; no fresh model evidence review is claimed for those retries.

Hardware/repair time and estimated-cost limits exclude initial generation time. Initial generation has the existing coding-agent limits; its recorded tokens are included in the subsequent phase budget. Unknown GPU rates, including an unpriced local cloud tunnel, cannot enforce an estimated cost bound and are reported as unknown. Already submitted inference can finish after cancellation. Interrupted device execution is retained for explicit recovery rather than silently replayed.

## Scenario coverage

| Scenario | Validation |
| --- | --- |
| Generate and compile | Studio replay against installed Momentum and Official SDKs |
| Compiler failure and repair | Existing milestone-3 replay asserts first compile failure, subsequent repaired compile and traces |
| Hardware success | Recorded live baseline plus deterministic supervisor/Studio tests |
| Hardware failure and model repair | Feedback-loop replay; separate actual model-tool replay patches counter cap nine to eight and compiles with Official SDK |
| Persistent failure | Repeated-observation, unchanged-source, max-repair and budget tests |
| Browser disconnection | Separate HTTP clients, durable history/archive and SSE Last-Event-ID reconnect tests |
| Cancellation | Queued cancellation, active hardware child termination and local compiler deadline interruption tests |
| Device loss | Both manual and automatic paths persist transport failure without source repair or PASS |
| Hash mismatch | Handoff, retest and download integrity tests |
| Unavailable API | Complete Studio worker replay with a nonexistent API; real compiler failure and no published artifact |
| Incomplete requirement verification | Partial-result classification and callback gate tests; retained baseline remains scoped |
| Concurrent hardware jobs | Cross-run device-lock and duplicate-worker claim tests |

The repaired replay artifact is `.local/studio-feedback-offline-20261107/real-repair/verification/repairs/0001/app.fap`, SHA256 `bf3337cc4d3107867ee8ebac01d911a5791a190094d47699e45817d1f7c3b2f7`. Its source, model-tool trace and compiler evidence are adjacent. `.local/autonomous-studio-20261107/replayed-repair-source.zip` includes explicit replay provenance. This artifact was compiled offline and was **not** tested on the physical device.

## Pending live acceptance

`.local/autonomous-studio-20261107/live-validation-plan.json` defines one proposed session with a $10 estimated compute budget: a Studio prompt-to-device counter run, followed by an explicitly seeded saturation defect to exercise real hardware feedback and Qwen repair. It is awaiting user approval. That amount is not a hard billing cap. No cloud operation was launched for this plan.

Final integration validation: **404 development offline tests passed** (77 prerequisite tests deselected), **529 hardware offline tests passed**, and **7 selected installed-SDK replay checks passed**. JavaScript syntax and `git diff --check` passed. Machine-readable receipts: `docs/evidence/autonomous_studio_20261107.json`.
