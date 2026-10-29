# Working checklist: from the current build to a trained model

Use this page for day-to-day work. The [master plan](TRAINING_AND_FINETUNING_MASTER_PLAN.md) explains the design; the [implementation checklist](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) holds the full requirements. Keep **one active gate** at a time. A feature is complete only when its check passes and the evidence is saved.

## Repeatable commands

Run `make setup` once. Use `make quick` during a ticket. Use `make gate-1`, `make gate-2`, or `make gate-3` before closing the corresponding milestone. `make gate-2` rebuilds the corpus and indexes in order, removes the generated dense-vector caches, and regenerates both evaluations, so it takes longer than `make quick`. After changing RAG data or code, run Gate 2 before Gate 3; the harness integration test may otherwise spend minutes initializing/rebuilding embeddings. Run `make help` for the command list. The commands stop on failure; they do not certify that every acceptance criterion is correct. Milestones 4–6 get their own commands when their benchmark, dataset, and training runners exist.

After a gate run, add a short record to the relevant ticket or review: **date; Git revision; firmware pin; exact command; result; generated artifact/digest; reviewer; open limitation.** Keep raw logs and per-task traces with the run when they affect the decision. This lets the next person reproduce the result without relying on a claim in a plan.

## The five steps

| Step | Do this | Save this evidence | Move on when… |
| --- | --- | --- | --- |
| **1. Make retrieval trustworthy — complete (`0e01c93`)** | Work through the [Milestone 2 findings](MILESTONE_2_REVIEW.md), starting with private APIs, stale revisions/caches, and benchmark scoring. | A small diff and regression test per defect; regenerated corpus/index fingerprints; corrected dev and held-out retrieval results. | Export-only searches exclude private APIs, only approved firmware data loads, ground truth exists, and all retrieval tests pass on rebuilt artifacts. |
| **2. Freeze the coding harness — active** | Check the already implemented agent tools and traces on fresh workspaces. Keep demo apps separate from evaluation tasks. | Passing harness tests, fresh uFBT build logs, `.fap` hashes, and failure traces. | A new app and a broken app can be built/repaired with an auditable trace; premature success and repeated failure stop correctly. |
| **3. Measure the base model** | Create the master plan's held-out coding tasks. Run each with the same model and limits as **A: no RAG** and **B: corrected RAG**. | Task specs, frozen task-family split, prompt/model/pin versions, per-task traces, build and functional checks, A/B scorecard. | Every task has an independent verdict; the baseline identifies real failure patterns. |
| **4. Build a verified pilot** | Generate a small dry run from failures and pinned source, inspect it, then grow toward **up to 300 accepted rows**. | Source links and hashes, exact prompt/answer, build and resource checks, rejection reasons, deduplication and family-split report. | Every accepted row passes independent checks and no evaluation family enters training. |
| **5. Fine-tune once and compare** | Train one pilot adapter; rerun the same tasks as **C: SFT without RAG** and **D: SFT with RAG**. | Data/model/config hashes, training log, A/B/C/D scorecard, regressions, cost. | D beats B under the master plan's go/no-go gate without unacceptable regressions; otherwise diagnose failures before scaling. |

The 1,800-row dataset, reranker, community Scout, directional ablation, export variants, and extra inference agents stay **parked** until Step 5 shows a reason to build them. Development agents can still work on independent tickets in isolated worktrees.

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

1. **Step 1 (Milestone 2 Gate 2) is verified at `0e01c93`:** All 11 findings in [`MILESTONE_2_REVIEW.md`](MILESTONE_2_REVIEW.md) have regression coverage in [`tests/test_rag_milestone2.py`](tests/test_rag_milestone2.py) (`16 passed`), rebuilt artifacts (`chunks_digest = 6841ae1f...`), and recorded scores in [`IMPLEMENTATION_PLAN.md` §5](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates).
2. **Active — Step 2 & Step 3 (Freeze harness & measure the base model):** Freeze the task, tool, trace, and verification schemas for Milestone 3, then define the held-out coding task set for Milestone 4 (**Config A: no RAG** vs. **Config B: corrected RAG**).
3. Do not start dataset generation (Milestone 5) until the A/B coding scorecard exists.

If a check fails, stay on that step. Fix the cause or explicitly narrow the claim; do not advance because a summary table says “complete.”
