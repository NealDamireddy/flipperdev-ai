# Batch 028 TRAIN authoring report

Authored one additional SimpleArray workflow for a sensor calibration table keyed by channel. It looks up the exact channel, applies a Q8 gain with a signed offset, rounds the fixed-point result, and verifies that an unknown channel leaves the previous output unchanged. The novelty card compares it with the selected export’s sorted threshold classifier and calls out the different lookup algorithm.

The seed validates against the frozen train registry. The exact app source passed a standalone host run against pinned `simple_array.c`; the only allocator adaptation is the calloc-backed zero-fill contract documented in pinned firmware memory management. This is not a full firmware SDK or device run.

Candidate SHA-256: `bd526a68883064d37874eb44475efa86728b2d287fe3edec1d399e5d1270558b`. Source/runtime hashes are in `train_scratch/evidence.json`.
