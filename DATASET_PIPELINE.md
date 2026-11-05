# Resumable synthetic dataset pipeline

This pipeline builds a small, review-gated FlipperDev dataset from source-grounded app tasks. The pilot config assigns three C app programs, one instruction each, across train, validation, and test. It is diagnostic only; it does not scale generation or train a model.

## Replay, pause, and resume

From the repository root, choose a **new, unused** run directory. The commands below use `data/runs/dataset_pipeline_pilot_run1` as an example. `--stop-after generated` is a durable pause after the generated candidates are written. Rerun against the same run directory to continue through verification and review intake:

```sh
PYTHONPATH=src .venv/bin/python -m flipperdev.data_pipeline.dataset_pipeline \
  --config configs/dataset_pipeline_pilot.json \
  --run-dir data/runs/dataset_pipeline_pilot_run1 \
  --stop-after generated

PYTHONPATH=src .venv/bin/python -m flipperdev.data_pipeline.dataset_pipeline \
  --config configs/dataset_pipeline_pilot.json \
  --run-dir data/runs/dataset_pipeline_pilot_run1
```

To pause after automated verification instead, use `--stop-after verified`; invoke the same command again without `--stop-after` to continue. The command is resumable: completed generation and verification stages are checkpointed and checked for corruption before reuse. An `awaiting_review` status means review dispositions are missing; add the required receipts to the configured review JSONL and rerun with the same run directory. A completed run publishes its release under `<run-dir>/release`.

Frozen inputs include the config, assignment, firmware pin, source manifest and referenced pinned source files, replay candidate data, relevant pipeline/verifier/build code, and prior export rows. If one of these changes, resume fails closed; choose a new run directory for changed inputs. Reviews are the later appendable intake: once a review has been applied to a run, changing that row or its evidence requires a new run directory. Do not edit a checkpoint to force a resume.

## Review receipts

Each nonblank line in the review file is one JSON object with this shape:

```json
{
  "candidate_id": "example_candidate",
  "answer_sha256": "<sha256 of canonical exact_answer_files JSON>",
  "reviewer": "independent reviewer/session identifier",
  "verdict": "accepted",
  "reasons": ["Independent source-level behavior and lifecycle review passed."],
  "evidence_path": "../../evidence/reviews/example_candidate.json",
  "evidence_sha256": "<sha256 of the evidence file>",
  "source_binding": {
    "furi/core/example.h": "<sha256 from the pinned source manifest>"
  }
}
```

`answer_sha256` is SHA-256 over `exact_answer_files` serialized as UTF-8 JSON with sorted keys, compact separators `(',', ':')`, and `ensure_ascii=False`. Evidence paths are relative to the review JSONL file; the evidence file must exist and match `evidence_sha256`. Accepted rows also require a nonempty independent reviewer distinct from the generator session, a path-to-digest `source_binding` matching the pinned manifest, and a candidate that passed automated gates. A rejection must include reasons and remains a recorded disposition. Missing review rows leave the run awaiting review; automated verification never implies acceptance. These receipts record an independent review decision; they are not proof of correctness, human approval, or official approval.

## Source boundaries and generation modes

Pinned-corpus collection and public-source intake are separate stages. This pipeline consumes the already pinned corpus manifest and source files whose hashes match the firmware pin. It does not promote quarantined or discovery-only material from `data/public_source_intake_v1`; that intake remains separate until its exact source, license evidence, and verification requirements are resolved.

The pilot uses replay mode and the saved revision-2 candidate file. Replay preserves the original generator metadata and records replay as a pipeline stage. For a separate live-generation config, explicitly select `generation.mode: "ollama"`, an exact local Ollama model ID, `base_url` using HTTP localhost, `temperature: 0`, and `max_output_tokens: 8192`. The config must also provide `model_digest`: the model's 64-character SHA-256 digest reported by the local Ollama `/api/tags` endpoint for that exact model ID. The pipeline checks that configured digest against `/api/tags` before generating and checks the response model ID. Live generation is opt-in; it has not been exercised by the replay config. Temperature zero and a pinned digest do not make model output reproducible, so preserve raw responses and prompt evidence. No OpenAI/API key, remote model endpoint, or cloud generation setup is used or supported here.

## Verification, licensing, and limitations

Automated gates include pinned provenance and SDK checks, fresh isolated compilation for app candidates, resource/API checks, and split/leakage checks against assigned candidates and configured prior exports. Compilation establishes build success only; the pipeline does not execute a FAP or claim runtime or device behavior. Fixture tests inject the lightweight verifier seam to exercise resume, corruption, isolation, and publication behavior; run them with `PYTHONPATH=src .venv/bin/python -m pytest tests/test_dataset_pipeline.py`. Final acceptance should also run the three pilot candidates against the real pinned compiler using the replay command above without `--stop-after`, then retain its logs, source hashes, and artifact hashes. Do not describe a compile as runtime execution.

Release attribution must retain source repository, commit, source paths and hashes, license identifiers/notices, and the applicable pinned license text. The presence of a repository license file or manifest label is evidence for review, not blanket legal clearance. The dataset is diagnostic: source material may occur in RAG, so its test split is not untouched confirmatory evaluation. No official endorsement or legal guarantee is implied.

## Verified pilot result

The [real-compiler reproducibility report](data/dataset_pipeline_pilot/runs/repro_20261029T095148Z/reproducibility_report.json) records a completed pilot with one train, one validation, and one test program. It paused after generation, resumed through fresh pinned compilation, completed review/export, resumed again without modifying generation or verification artifacts, and compared against a second clean replay. Every release file was byte-identical across those runs.

- [Release manifest](data/dataset_pipeline_pilot/runs/repro_20261029T095148Z/resumed/release/manifest.json)
- [Training data](data/dataset_pipeline_pilot/runs/repro_20261029T095148Z/resumed/release/train.jsonl)
- [Validation data](data/dataset_pipeline_pilot/runs/repro_20261029T095148Z/resumed/release/validation.jsonl)
- [Test data](data/dataset_pipeline_pilot/runs/repro_20261029T095148Z/resumed/release/test.jsonl)

The focused pipeline suite passes 27 tests, including mocked local-generation wiring. A broader suite run had 83 passes and one unrelated existing failure: `test_rejected_candidates_independent_gates_and_deduplication` expects the missing `acc_01_bucket_a_view_port_orientation` seed. That historical stale-fixture reference was corrected before the Git checkpoint; the current focused pipeline, aggregation, audit, queue, synthetic-data, pilot, evaluation, and harness suites pass all 78 tests.

Compiled FAP hashes can differ between fresh builds. They remain intact in each run's verification evidence, but are intentionally omitted from deterministic training rows. This proves dataset release reproducibility, not reproducible binaries. The build wrapper retains a combined compiler output tail and diagnostics rather than complete separate stdout/stderr streams. The older legacy compile helper and the new pipeline share SDK state: run real compiler tests serially, not concurrently with other legacy builds.

The actual acceptance run used cached Luna generations; no live Ollama inference, fine-tuning, cloud rental, or scaling was performed. Live generation has mocked-interface coverage only. That statement describes the historical pilot. The authorized production workflow below uses native Luna authors; Ollama generation is not a prerequisite.

## Native Luna production run

The current production target is 1,800 accepted examples, with 1,440 training, 180 validation, and 180 test rows. Native GPT-6-Luna agents at medium effort author candidates; a separate Luna session reviews them. No Qwen generation is used. `generation.mode: replay` imports these newly authored, saved candidate files into deterministic verification; it does not call a generator model.

See `data/luna_dataset_1800/family_registry.json` for fixed family assignments and `data/luna_dataset_1800/progress.json` for the latest accepted releases. Original rejected candidates remain preserved. A corrected batch version replaces its previous release in the aggregate count; unchanged rows must never count twice. Candidate counts are not accepted counts. Different repair tasks may share a correct answer within one split, so row counts are not counts of independent programs.

Reviewers reject superficial paraphrases or constant substitutions used to fill the quota. Generation and review proceed in bounded batches, with SDK builds serialized to avoid shared toolchain races. Technical verification remains compilation and source review, not physical-device execution. The existing diagnostic limitation for comparison with RAG still applies.

## Independently verified audit repairs

The October 30 audit repair workflow stages whole-batch revisions and preserves original releases. Native GPT-6.1-Sol medium repair authors record their actual model/session plus `generator.revision_of` containing the original candidate ID, answer hash, and Luna generator metadata. Staging requires that parent to match the currently selected release; arbitrary new Sol-generated examples are not admitted through this repair route. A separate reviewer verifies the changed prompt, explanation and exact files, including annotation-only repairs whose answer hash may be unchanged, before issuing new bound receipts. Unchanged rows retain their original author and review attribution. Publication replaces selected batch revisions atomically and reruns selected-evidence integrity checks.

## Community application catalog discovery

`python -m flipperdev.data_pipeline.application_catalog` imports the official app catalog at an explicit commit into a separate source review queue and can capture bounded source snapshots for selected app IDs. The historical `data/application_catalog_intake_v1/README.md` and intake snapshot were removed during cleanup. Use `python -m flipperdev.data_pipeline.application_catalog --help` for the current importer interface; no retained catalog snapshot is asserted here. The importer preserves catalog/source revisions, subdirectories, hashes, and repository grouping; it assigns no train/test split and never exports training rows. Existing pinned-corpus provenance gates remain enforced. External-source admission and candidate verification are still required before catalog-derived examples can be used for training.
