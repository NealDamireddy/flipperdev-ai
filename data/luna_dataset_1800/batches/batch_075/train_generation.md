# Batch 075 authoring report

Candidate JSONL SHA-256: `a32cd2a29cde2e55f961526ef256a310ceb7b4b7e771f79a0c86edcb6b5d09d3`. Three standalone TRAIN apps were authored with complete FAM/C files.

## Novelty cards

1. `b075_train_csv_keyed_snapshot_merge` merges two CSV-like integer snapshots by key with first-seen order and rightmost value precedence. B065 handled one quoted CSV record; B065 stable dedup preserved first records; this app merges two sources and applies later values while retaining stable key order.
2. `b075_train_simple_array_fragment_reassembly` reconstructs a six-byte payload from out-of-order fragments with a presence mask, idempotent identical overlap and transactional rejection of conflicting/out-of-bounds fragments. This is distinct from B024 parsing a complete frame and B075's independent keyed-table merge.
3. `b075_train_simple_array_duration_histogram_p90` computes four defined duration bins and nearest-rank P90 without modifying the source array. B069 covered a median/deadband outlier decision; this is a histogram plus percentile summary with a different statistic and bin contract.

## Provenance and verification

Schema validation passed 3/3 and candidate IDs are unique. Source bindings use registered TRAIN families and pinned GPL-3.0 source definitions at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Native author metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.

All three exact candidate apps compiled and exited 0 against pinned SimpleArray and, for the owned-record merger, pinned FuriString: report `data/luna_dataset_1800/host_oracle_trial/b075_simple_array_apps_r2/report.json` SHA-256 `81b7a64e15c75c7f1cbbf795114df53320c9e940114eb4a56a42f926a12e484c`. The allocator wrapper reproduces the documented `pvPortMalloc` zero-fill contract with calloc; no SimpleArray behavior is mocked. No firmware SDK build or device behavior is claimed. The duration app avoids initializing a zero-count SimpleArray because the pinned API requires positive count; its defensive null-input test preserves the previous summary.
