# Batch 021 TRAIN behavior repairs — revision 3

This revision changes only the correction target for `b021_train_repair_b004_train_str_04`. It now uses the exact answer files from the accepted batch004 revision2 release (four-byte replacement span), not the earlier stale answer from batch004’s initial release. The original broken input remains byte-for-byte unchanged. B005 is unchanged.

Both original broken apps and both corrected apps were rerun through the actual pinned-source host oracle. The two original inputs failed on their documented assertion; both corrected apps passed. This is host runtime evidence, not a firmware SDK build or device test.

Candidate SHA-256: `4a3a77c76b0f08f4e34710ded7aef0fff1b71ab144ac5eba4db8414489ef1465`. Detailed report/source hashes: `train_scratch/revision3_evidence.json`.
