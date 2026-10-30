# FlipperDev synthetic pilot

The exporter produced 18 instruction/code-message rows: 12 train, 3 validation, and 3 test. These are derived from only six independent parent programs and families: four train parents, one validation parent, and one test parent, with three instruction framings per program. The rows are not 18 independent coding tasks.

Instructions and rationales were authored natively by an agent; the parent answer code was reused unchanged. The exporter carries source paths, revision, GPL-3.0 license, hashes, and build-verification metadata into each record. The reported `ufbt` success belongs to each accepted parent source record. Exported examples were not freshly compiled or behaviorally validated.

This pilot is narrow and uses instruction variations over a small set of existing programs. It is useful for checking dataset/export/training plumbing, not for asserting production quality. The existing test split is a pipeline diagnostic: it has one parent family and may already be represented in the retrieval corpus, so it is not an untouched final evaluation set. No model scores or improvement claims are available.

## Reproduce the export

From the repository root, use a new output directory (the exporter refuses to overwrite an existing one):

```sh
PYTHONPATH=src python -m flipperdev.data_pipeline.synthetic_dataset \
  --instructions data/synthetic_pilot_v1/instructions.jsonl \
  --parents data/pilot_dry_run/accepted.jsonl \
  --output-dir data/synthetic_pilot_v1/export-rerun-2026-10-29
```

The generated pilot export is under `export/`. Its manifest records 12/3/3 split counts and hashes; the instruction input SHA256 is `2f62f0d4d379246886cf004f829d63572eeec08c9de9d166bb760273d9751db1`, parent input SHA256 is `12f68a35ba377860c93eccc8aa2ad970fd84769be6d1e6411222b3037e44ff94`, and output SHA256 values are recorded in `export/manifest.json`.

See [comparison_plan.json](comparison_plan.json) for a proposed, not-run A/B/C/D experiment. Final evaluation requires new held-out task families, training, and repaired benchmark provenance/provider reliability first.
