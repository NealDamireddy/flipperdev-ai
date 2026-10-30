# Batch 067 authoring report

Candidate JSONL SHA-256: `99b93a9f8e2e9a2f80a448215ee21b05ff116964976b34c9e4e3fd541a553f29`.

## Novelty cards

1. `b067_train_extend_simple_array_half_open_interval_merge` extends the accepted scalar threshold-sorting app with structured half-open interval union. It sorts pairs, merges strict overlap while retaining adjacent endpoints as separate, and preserves the output on invalid intervals. This differs from threshold band classification and from B065 stable record dedup.
2. `b067_train_extend_string_log_severity_time_window` extends the fixed status-log app with line validation, severity filtering, half-open timestamp selection, stable output order, and summary counts. It is a real log-selection workflow, not another formatted-string/checksum smoke case.
3. `b067_train_extend_escaped_config_overlay_last_wins` extends the accepted numeric SET transaction with an escaped string key/value overlay, restricted keys, last-wins duplicate behavior, and staged rollback. This is distinct from the parent's integer command grammar and from B040's semicolon token redactor.

Rejected near-duplicates: I did not add another CSV record parser or percent decoder because B065 already contains those distinct cards; I did not add stable dedup because B065 covers that behavior. I also avoided a second sorted threshold/classifier task because B024 already sorts thresholds.

## Provenance and verification

All three candidates remain TRAIN and copy their accepted parent files/FAM and pinned GPL-3.0 source metadata at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Native author metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. RawCandidateSeed validation passed 3/3. The exact parents and extensions passed pinned-source host pairs (6/6).

- Interval merge report: `data/luna_dataset_1800/host_oracle_trial/b067_interval_pair_r1/report.json` SHA-256 `0993b3b8a1e9d5004547eacc75f3366a0035a3988bf0f70c0d414fb261a7ffde`.
- Log filter report: `data/luna_dataset_1800/host_oracle_trial/b067_log_pair_r2/report.json` SHA-256 `13691819cf9dd76776e3a02df91180d6071320a2635501735519f77b034e2005`.
- Escaped overlay report: `data/luna_dataset_1800/host_oracle_trial/b067_overlay_pair_r3/report.json` SHA-256 `c61f4d1bee784386c0d9d7aa128f9055e02066523e3252491fa84121fdf5c426`.

The SimpleArray pair uses the documented calloc zero-fill allocator adapter and actual pinned SimpleArray implementation. No firmware SDK build or physical device behavior is claimed.
