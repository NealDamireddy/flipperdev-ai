# Synthetic batch v2 independent verification plan

Run status: PREPARED — awaiting generator readiness; candidate inputs not reviewed.
Assignment: data/synthetic_batch_v2/assignment.json.
Firmware pin: configs/firmware_pin.yaml, Momentum commit d3f89dfe2ef6b01839201598e9be1590cba80322, API version 87.1, pin_version 1. The checked-out Momentum-Firmware HEAD matches this commit. Firmware files are read-only references.

## Independent checks per candidate

1. Validate raw seed schema and assignment identity, fixed candidate id/family/split/source paths/behavior; require complete code and exact application.fam entry point.
2. Run verify_and_build_candidate_record(seed, load_corpus_manifest_index(), SdkSymbolOracle(), seen) as the standard provenance/license/truncation/API/family/build/resource/dedup gate. Do not treat generator-authored checks as evidence.
3. Independently recompute provenance: compare repo key, pinned commit/version, source paths, corpus manifest blob and SHA-256 values, disk SHA-256; verify approved manifest licenses.
4. Inspect actual pinned headers and implementation semantics. Check assertions in candidate source match requested behavior and return-value contracts. Inspect every allocation/free and all error/early-return paths. A successful compile establishes buildability only; assertions are not claimed executed on target.
5. Scan the complete prompt, rationale, all answer source, paths, and instruction row for any exact held-out family identifier/path/symbol. Apply strict any-identifier matching, beyond the permissive shared checker. Compare source path, family, normalized answer, and instruction with v1 and among v2 rows. Keep assignment split fixed. v1 test/validation families cannot enter v2 train; v2 test cannot overlap either batch's training families/sources/answers/instructions.
6. Check answer originality against v1 answers and pinned reference files. Reject copied reference programs; source-grounded API use alone is not a copy.
7. Freshly compile each exact candidate in retained workspaces/<candidate_id>/ using pinned offline uFBT, and save stdout/stderr, return status, diagnostics, pre-build source hashes, exact FAP hash/size, and SDK pin evidence in this immutable run directory. Run the deliberate syntax-error negative control once in its own workspace; it must fail and produce no accepted positive artifact.
8. Accept only when every gate and static behavior/resource review passes. Write accepted/rejected PilotCandidateRecord JSONL and exactly one exporter-schema instruction row per accepted candidate; retain original split and generator metadata and use seed.architectural_explanation as rationale. Preserve full rejection reasons and evidence.

## Readiness boundary

Do not read candidates.jsonl or generator outputs until the parent reports generator readiness. Do not modify Momentum-Firmware or application/source files. Do not execute FAP/ARM binaries or claim hardware/runtime behavior.
