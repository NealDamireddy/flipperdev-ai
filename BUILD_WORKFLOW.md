# Working checklist: from the current build to a trained model

Use this page for day-to-day work. The [current execution map](TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map) is the status authority; the [implementation checklist](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) holds the full requirements. Keep **one active gate** at a time. A feature is complete only when its check passes and the evidence is saved.

## Repeatable commands

Run `make setup` for the full Python environment after following the [firmware checkout setup](docs/FLIPPERDEV.md#setup-and-verification). Use `make quick` during a parser/filter ticket. For app creation and controller commands, use the [agent build workflow](docs/AGENT_BUILD_WORKFLOW.md). The commands stop on failure; they do not certify that every acceptance criterion is correct. Run `make help` for the current inventory.

| Command | What it checks or produces | Prerequisites and limits |
| --- | --- | --- |
| `make test-offline` | Tests selected by `not corpus and not ufbt and not artifacts` | Existing environment with test dependencies; retains offline tests in mixed modules and does not provision external artifacts |
| `make test-integration` | Complementary tests selected by `corpus or ufbt or artifacts` | Separately provisioned pinned checkouts/SDK/generated evidence; does not create those prerequisites |
| `make gate-1` | Corpus audit, uFBT smoke build, foundation tests | Pinned checkouts; may provision the pinned SDK/toolchain |
| `make gate-2` | Rebuilt corpus/indexes, retrieval evaluations and RAG tests | Full RAG environment; deletes generated dense caches and rebuilds embeddings; historical passing scores do not certify current code |
| `make gate-3` | Harness regression tests and demonstration builds | Required SDK/RAG artifacts; scripted/demo behavior does not measure general model quality |
| `make gate-4` | M4 task-feasibility and evaluation regression tests | Pinned SDK/corpus; this target does not run a new live A/B model benchmark |
| `make gate-5-dry-run` | Pilot dry-run pipeline and its verification tests | Pinned SDK/source prerequisites; not a production dataset completion or training gate |

After changing RAG data or code, rebuild the affected artifacts before dependent
harness integration checks. No `gate-6` target or automatic training/effectiveness
gate exists. Live model evaluations and training need their own frozen protocol,
explicit configuration and saved evidence.

After a gate run, add a short record to the relevant ticket or review: **date; Git revision; firmware pin; exact command; result; generated artifact/digest; reviewer; open limitation.** Keep raw logs and per-task traces with the run when they affect the decision. This lets the next person reproduce the result without relying on a claim in a plan.

## Workstreams and remaining gates

| Step | Do this | Save this evidence | Move on when… |
| --- | --- | --- | --- |
| **1. Maintain retrieval correctness** | Preserve the original Gate 2 corrections and verify subsequent SDK/context changes. | Focused regressions, corpus/index fingerprints and regenerated retrieval results. | Current required checks pass against the pinned inputs; historical `0e01c93` evidence remains a baseline. |
| **2. Verify the implemented development workflow** | Check fresh-workspace creation, follow-up edits, build failure/timeout and evidence freshness; keep demos separate from evaluation. | Tests, fresh uFBT logs, `.fap`/source hashes and independent host behavior receipts. | Each advertised path has current evidence; live Studio and any device behavior remain explicitly untested until exercised. |
| **3. Establish a controlled coding baseline** | Reconcile the historical M4 scorecard/traces and freeze fresh confirmatory tasks. Run **A: base without RAG** and **B: same base with RAG**. | Task-family and retrieval exclusions, model/pin/budget identities, traces, functional checks and A/B scorecard. | Every task has an independent verdict and the comparison supports its stated claim. |
| **4. Maintain the selected dataset** | Use the export selected by [progress.json](data/luna_dataset_1800/progress.json): 570 rows toward a 1,800 target, not a completed 1,800-row release. | Source/license/reviewer hashes, build and applicable behavior checks, quarantine, deduplication and family splits. | Selected rows remain reproducible and excluded evaluation groups cannot leak into training/retrieval; untested device behavior stays explicit. |
| **5. Evaluate the existing tuning checkpoint** | Use the successful one-epoch control as a recorded checkpoint; evaluate **C: adapter without RAG** and **D: adapter with RAG** against matching A/B controls. | Frozen data/model/index/config hashes, A/B/C/D scorecard, uncertainty, regressions and cost. | The controlled comparison meets the master plan's quality gate; training success alone does not establish improvement. |

Dataset expansion and a tuning control already occurred beyond the original
300-row pilot proposal. That history does not waive the remaining effectiveness
gate. Further scaling, reranking, community Scout, directional ablation and extra
inference agents need evidence of a specific benefit. This checklist does not
authorize new training, cloud spending or device deployment.

## A reliable work cycle for each ticket

1. **Name one behavior and one failure case.** Example: “With `require_exported=True`, `storage_dir_rewind` must not appear because the SDK marks it private.” Link the source and the relevant plan criterion.
2. **Write the check first or alongside the fix.** Prefer a test that would fail on the old behavior. For app work, define a fresh uFBT build and any functional or resource checks before coding.
3. **Make the smallest change that passes.** Keep unrelated cleanup out of the ticket. If two agents work in parallel, give them separate worktrees and non-overlapping ownership.
4. **Verify independently.** Run focused tests, then the affected integration gate. Inspect the actual output, logs, and diff. A compiler pass proves the code builds; it does not prove the requested behavior or safe resource use.
5. **Record the decision.** Save the command, result, firmware pin, artifact hash, remaining limitation, and reviewer verdict. Update the checkbox only after the evidence exists.

For an agent assignment, use a short contract:

> **Task:** [one behavior]. **Relevant files:** [paths]. **Pass condition:** [observable result and command]. **Constraints:** pinned Momentum revision; no evaluation-task data in training; no unrelated edits. **Return:** changed files, test/build output, risks, and a reviewable diff.

Give a verifier the same pass condition **without treating the implementer's test as sufficient evidence**. Ask it to try a boundary case and a fresh build or index where appropriate.

## What to do next

1. Close current development-layer correctness checks and save their exact revision/results. Keep offline regressions, provisioned integration builds, independent task behavior and device acceptance separate.
2. Finish the remaining live Studio evidence only when that run is authorized; the [recorded controller trials](docs/evidence/controller_workflow_20261104.json) do not exercise the browser path.
3. Before claiming model effectiveness or choosing further training/scaling, freeze fresh confirmatory tasks and complete the controlled A/B/C/D comparison. Existing dataset and tuning artifacts remain diagnostic inputs, not proof that this gate passed.

If a check fails, stay on that step. Fix the cause or explicitly narrow the claim; do not advance because a summary table says “complete.”
