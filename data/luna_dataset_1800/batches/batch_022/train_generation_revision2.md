# Batch 022 TRAIN revision 2

This immutable revision corrects only `b022_train_strint_01`. It now scans an ASCII-digit-only grammar before calling `strint_to_uint32`, thereby rejecting signs, whitespace, extra/missing components, overflow, and trailing junk. The exact app runs all eight negative cases while asserting that failure preserves the prior packed address. The six previously accepted candidate answer maps are byte-for-byte unchanged. The previously rejected MAC candidate remains unchanged and rejected.

The revised IPv4 app passed the actual pinned-source host runner. Firmware SDK builds remain for independent review. No progress/export state or earlier batch artifacts were changed.

Candidate SHA-256: `904a30f52cd91d525d8699e61f674514b268198a857f08f15900825390dfb433`. Detailed hashes/results: `train_scratch/revision2_evidence.json`.
