# Audit repairs admitted — lead final decision

All **33 held rows and seven advisory rows** have been corrected, independently verified and reintegrated. The active dataset is `data/luna_dataset_1800/export_auto_58537c9899f28b16`: **570 accepted rows, 381 train, 98 validation, 91 test**.

Two native GPT-6.1-Sol medium repair authors handled 20 rows each. A fresh independent verifier (session01a18ba5-6044-75e2-8e60-36fbe442b32e) inspected all 40 original/revised contracts, required corrections, executed independent checks and issued 40 accepted evidence-bound receipts. The host reviewed the report, verified exact seed/answer/source/evidence bindings and made the final acceptance decision before publication.

## Verification

- All 40 changed rows passed fresh full pinned SDK/FAP gates;29 whole-batch runs freshly checked276 candidates.
- 25 actual-source host app executions;13 additional bounded reducer/call-recording/layout checks;two annotation-only cases received source review plus SDK builds.
- Independent boundary tests reproduce original failures and show repairs passing. Fault-injection variants establish stronger carry, output-capacity, duplicate-record and undo-capacity tests.
- Two diagnostic stack entry frames dropped to72 bytes each; property-prefix example now allocates8192 bytes for its2072-byte entry frame. Complete call-chain/device stack behavior remains outside the claim.
- 27 relevant tool regression tests passed, including rejection of unbound repair authorship and stale parent hashes.
- Active selected-evidence audit passed:574 review receipts/evidence files, four existing quarantined rows excluded,570 accepted rows.
- Final before/after comparison finds **exactly40 changed rows and530 identical rows**, no ID additions/removals, and unchanged original quarantine.

The new release resolves every row in the October29 audit hold/advisory list. Original audit reports and hold manifest remain historical evidence; `resolution.json` records their superseding dispositions. No physical-device, scheduler, complete renderer or fine-tuning quality claim is made. This remains a diagnostic dataset; use fresh confirmatory tasks for the later A/B/C/D study.

## Provenance and publication

Repairs retain original candidate IDs, family/split assignment, target source attribution and licenses. The actual Sol repair session/model is recorded with original Luna parent identity and answer hash. A narrow admission rule validates these parent bindings; models are never mislabeled to bypass provenance. Untouched rows retain their original receipts and evidence.

All 29 batch revisions were assembled and audited through a temporary progress selection before atomically replacing active progress. Old releases and evidence remain available. No cloud training, device deployment, commit or remote publishing occurred.

## Evidence

- `lead_acceptance.json`: host acceptance and limits.
- `verification/REPORT.md`: independent full report and40 row links.
- `verification/reviews.jsonl`: immutable independent verdicts.
- `active_integrity.json`, `final_comparison.json`: final release checks.
- `repair_a/changes.json`, `repair_b/changes.json`: exact before/after deltas.
- `stages.json`, `resume_logs.json`, `publication.json`: staging and publication trail.
- `stage_revisions.py`, `finalize_release.py`: reproducible scoped assembly scripts; completed publication is not intended to be blindly rerun.

The initial incomplete `audit_repair_20261030` staging directories were superseded before verification/publication by `audit_repair_20261030_v2`; only the latter revisions are selected.
