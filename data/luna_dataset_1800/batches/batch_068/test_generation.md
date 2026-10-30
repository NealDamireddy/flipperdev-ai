# Batch 068 test generation

Two native Luna apps were authored for the registered TEST-only `scale_heatshrink_compression` family. One verifies a bounded record envelope with declared decoded-size enforcement and atomic publication; the other tests the buffered decoder’s exact/undersized output-capacity boundary using staging.

Both exact entrypoints passed the reusable actual-source Heatshrink host runner against pinned Momentum `compress.c`, Heatshrink, and uzlib dependencies. The runner’s disclosed `-fpack-struct=4` adaptation, dependency commits/licenses, source hashes, answer hashes, compile commands, and run results are in `data/luna_dataset_1800/host_oracle_trial/batch068_heatshrink/run_final/report.json`. Fixed payload bytes and expected lengths are independently specified in the candidate code and report. Repository `.venv` schema and source SHA/blob checks passed. Fresh SDK and source review remain independent.

A contemplated FlipperFormat 64-bit capability negotiation task was excluded: the actual pinned writer uses `%08lX` with `uint32_t` varargs, which is target-correct on the 32-bit firmware ABI but fails on the available LP64 host. The attempt and evidence are retained in `test_scratch/`; no candidate for it is included in the handoff.
