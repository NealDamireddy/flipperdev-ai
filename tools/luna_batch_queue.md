# Luna batch queue helper

`tools/luna_batch_queue.py` stages already-authored JSONL for independent review and publishes already-completed releases. It does not run candidate generation, compilation, or acceptance.

## Stage before verification

The reviewer should stage inputs immediately before running the frozen verifier. Candidate inputs are combined, checked for duplicate IDs, native Luna generator metadata, current family/split assignments, opposite-split source collisions, and matching pinned corpus hashes/license. Source paths must be registered in the current family registry or already appear in selected same-split releases or the two legacy exports. Assignment source lists and behavior prompts are copied exactly from each candidate seed. Existing staged files are reused only if their inputs, registry snapshot, assignment, and config are byte-identical; otherwise use a new revision directory.

```sh
python3 tools/luna_batch_queue.py stage \
  --batch-dir data/luna_dataset_1800/batches/batch_019 \
  --candidate-file data/luna_dataset_1800/batches/batch_019/train_candidates.jsonl \
  --candidate-file data/luna_dataset_1800/batches/batch_019/validation_candidates.jsonl
```

A revision uses `--revision revision2`; the command prints the stage and expected `run/` paths. The generated config references the latest releases selected in `progress.json`, both legacy exports, and the pinned firmware config using relative paths.

## Publish after verification

Only pass completed release directories. Repeat `--release` to replace several batches in one aggregation and one progress update. Publication verifies and aggregates the selected completed releases through `aggregate_luna_dataset.py`, replacing prior selected revisions for every named batch. It creates a deterministic new `export_auto_<hash>` directory and updates `progress.json` only after aggregation succeeds. Candidate, rejected, accepted, and quality-quarantined counts are recomputed from the selected release inputs. Older exports are retained. If `--quarantine` is omitted, the current quarantine named in progress is used.

```sh
python3 tools/luna_batch_queue.py publish \
  --release data/luna_dataset_1800/batches/batch_019/run/release
```

For a coordinated correction to multiple already-reviewed batches, provide each revised release in the same call:

```sh
python3 tools/luna_batch_queue.py publish \
  --release data/luna_dataset_1800/batches/batch_004/revision2/run/release \
  --release data/luna_dataset_1800/batches/batch_005/revision3/run/release \
  --quarantine data/luna_dataset_1800/quarantine_v7.json
```

For an alternate progress file, pass `--progress PATH` to either command. The tool refuses to overwrite changed staged inputs and does not change the frozen verifier or aggregator.
