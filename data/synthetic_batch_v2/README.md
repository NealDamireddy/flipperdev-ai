# Synthetic batch v2

This batch contains three newly authored, source-grounded Flipper applications, with one candidate assigned to each diagnostic split:

- **Train — string builder:** forms `MODE:READY`, checks its value and length, resets it, and checks the empty state.
- **Validation — semaphore capacity:** checks nonblocking acquire/release results and count transitions at empty and full capacity.
- **Test — event flag lifecycle:** sets two bits, waits for both without clearing them, explicitly clears one, and checks the remaining state.

## Verification and revision history

Independent Luna review and build roles checked provenance, API behavior, resource use, split leakage, and compilation. The first round compiled all three apps, but its static behavior review rejected the event-flag candidate: `furi_event_flag_clear` returns the flags before clearing. The corrected candidate checks that pre-clear result, then checks the remaining bit through `furi_event_flag_get`.

Revision 2 was independently reviewed and freshly built against the pinned firmware SDK. The final batch has **3 accepted candidates and 0 rejected candidates**, with one exported instruction per split. The original generator input remains preserved. Verification used fresh pinned builds and static source review only; no FAP or device code was run, so there is no runtime or hardware behavior claim.

- [Revision 2 candidate input](candidates_revision2.jsonl)
- [Final accepted records](revision2/accepted.jsonl)
- [Final rejected records](revision2/rejected.jsonl)
- [Final instruction rows](revision2/instructions.jsonl)
- [Train export](revision2/export/train.jsonl)
- [Validation export](revision2/export/validation.jsonl)
- [Test export](revision2/export/test.jsonl)
- [Final export manifest](revision2/export/manifest.json)
- [First-round independent verification report](verification/run_20261029T081254Z/verification_report.md)
- [Revision 2 independent verification report](revision2/verification/run_20261029T081642Z/verification_report.md)
- [Original candidates, preserved unchanged](candidates.jsonl)

## Scope and limitations

This is a diagnostic split, not untouched confirmatory evaluation: the source APIs may be present in RAG. The batch is for evaluation and review only; it does not scale the dataset or initiate model training.

**Next results checkpoint:** review downstream evaluation results for the three exported instructions. No further candidate generation is planned for this batch.
