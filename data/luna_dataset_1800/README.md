# Luna production dataset

Production continues toward **1,800 accepted examples**: 1,440 train, 180 validation, and 180 test. This is an incomplete, resumable dataset. Read `progress.json` for the current accepted counts, selected release paths, quarantine manifest, and export directory. Historical exports and failed revisions remain preserved; do not use the original `export/` as the current dataset or add counts across revisions.

Native GPT-6-Luna medium agents author candidates. A separate native Luna medium session reviews them and owns SDK builds and publication. No Qwen generation is used. Saved native-agent outputs are replayed through the verification pipeline. Audit corrections may be authored by native GPT-6.1-Sol medium agents, with explicit original Luna parent provenance and a separate independent verification session; see `DATASET_PIPELINE.md` for the repair admission rules.

## Acceptance and evidence

Accepted rows require pinned source and license attribution, SDK compilation, fixed-family split checks, independent semantic review, and hashed review evidence. Pure-memory workflows also use the actual pinned libraries for host execution where supported. Hardware, GUI interaction, and RTOS execution are not established by source review or a successful SDK build. Read each receipt for the actual checks and limitations.

The selected export includes source attribution, GPL license text, generator provenance, and review receipt hashes. Full build and review evidence remains beside each selected batch. `tools/audit_luna_selected_evidence.py` checks selected rows against their releases, evidence hashes, distinct author/reviewer identity, split placement, and quarantine exclusions after publication.

Family assignments in `family_registry.json` are fixed. New family proposals are not registered families. Related encoding/decoding APIs stay together; mechanical dependencies are distinguished from target behaviors. Only selected accepted releases count toward the target, never raw candidates or rejected revisions.

## Diversity and reproducibility

`duplicate_answer_context_audit_v1.json` audits the 498-row checkpoint. Its 52 shared-answer pairs consist of an original task and a distinct evidenced repair task in the same split. They are different inputs, not 52 additional independent programs. Future generation prioritizes new functional outcomes. Evaluation should report parent/answer-grouped results alongside row-weighted metrics to avoid overweighting repeated targets.

`reproducibility_498.json` records successful byte-identical aggregate reuse with selected releases supplied in reverse order and the saved registry snapshot. Earlier pipeline pilots established pause/resume and clean-run equality. These checks establish deterministic release assembly, not identical fresh model sampling or compiled binaries.

## Resume and evaluation limits

Use immutable ready handoffs and saved batch configurations. Changed candidates require a new revision; publish exactly one selected revision per batch. Preserve failed inputs and previous exports. `orchestration_state.json` records worker ownership and handoff rules; `progress.json` remains authoritative for counts and selected artifacts.

This is a diagnostic evaluation dataset: related source material may already occur in RAG. A fair later RAG/fine-tuned/hybrid comparison requires a retrieval-exclusion policy and fresh confirmatory test families. No fine-tuning, cloud GPU rental, device deployment, or RAG ingestion has been performed by this dataset workflow.

## Git checkpoints

Git checkpoints include the selected export named by `progress.json`, source candidates, batch releases, review receipts, build logs, source attribution, and verification scripts. Historical aggregate manifests and registry snapshots are retained; their repeated train/validation/test JSONL files are omitted from Git and can be regenerated from the manifests’ selected batch releases with `tools/aggregate_luna_dataset.py`. Do not interpret an omitted historical aggregate as a current accepted release.

Compiled host probes, SDK build products, local orchestration settings, and dependency clones stay local. Rebuild probes from their checked-in C/Python sources. Restore the pinned firmware checkout and corpus using the project setup instructions before rerunning SDK/source verification; host reports record the exact third-party dependency revisions and license evidence needed for their probes. Historical binary hashes document the original verification and are not promises of bit-identical recompilation on another machine.
