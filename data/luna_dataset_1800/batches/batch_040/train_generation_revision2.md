# Batch 040 revision 2

Immutable follow-up to the reviewer finding in `b040_train_extend_string_token_redaction`. The helper now rejects empty input and a trailing delimiter, which would create an empty field. Two new negative assertions verify both failures leave the last successful redacted output unchanged. Candidate IDs, split, parent lineage, all other answers, source metadata, and the other four complete rows are unchanged.

The reviewer asked the author to defer a host rerun until the active host audit/build window finishes. No host or SDK run was started for this revision. The previous r1 paired host evidence remains available but does not verify this edit.
