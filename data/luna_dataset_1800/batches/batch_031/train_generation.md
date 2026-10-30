# Batch 031 authoring report

- Author: native gpt-6-luna, medium; session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`.
- Split: train only. Candidate count: 3. Current selected export at authoring time: `export_auto_581fcaa9b960e195`.
- Novelty and defect comparison: `novelty_cards.md`.
- Candidate SHA-256 and reviewer handoff metadata: `ready.json`.
- Existing selected repair count was 47; none of the three parents is represented there.
- Every `exact_answer_files` map was copied byte-for-byte from its parent in the current selected export. Every `initial_broken_files` map contains the original app's full `application.fam` and C source from its original candidate. Archived `fresh_build.json` diagnostics were checked for all three failures.
- All seeds passed project `RawCandidateSeed` model validation; source SHA-256 and Git blob provenance matched. No SDK build or hardware run was performed. The independent reviewer should rerun broken-input failure and corrected-answer success.
