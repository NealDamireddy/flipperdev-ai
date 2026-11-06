"""Black-box contract tests for the resumable v1 dataset pipeline.

The fixture uses one real, pinned corpus seed and replaces only the expensive
candidate verifier. Input validation, stage commits, review binding, release,
and locking remain exercised through the public API.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import threading
from pathlib import Path

import pytest

pytestmark = pytest.mark.corpus

from flipperdev.data_pipeline import dataset_pipeline as pipeline

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "data" / "synthetic_batch_v2"


def _json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


@pytest.fixture
def case(tmp_path, monkeypatch):
    """A small fixture rooted in the repository's current pinned corpus."""
    assignment = json.loads((BATCH / "assignment.json").read_text())
    assignment["families"] = [assignment["families"][0]]
    assignment["families"][0]["split"] = "train"
    assignment_path = tmp_path / "assignment.json"
    assignment_path.write_text(json.dumps(assignment))

    original = json.loads((BATCH / "candidates.jsonl").read_text().splitlines()[0])
    original["split"] = "train"
    candidates_path = tmp_path / "candidates.jsonl"
    candidates_path.write_text(json.dumps(original) + "\n")

    pin_path = tmp_path / "firmware_pin.yaml"
    shutil.copyfile(ROOT / "configs" / "firmware_pin.yaml", pin_path)
    manifest = ROOT / "data" / "corpus" / "manifest.jsonl"
    config = {
        "schema_version": 1,
        "assignment": str(assignment_path),
        "generation": {"mode": "replay", "candidates": str(candidates_path)},
        "firmware_pin": str(pin_path),
        "reviews": "reviews.jsonl",
    }
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config))
    run_dir = tmp_path / "run"

    calls = []
    def verify(seed, *, evidence_dir):
        calls.append(seed["candidate_id"])
        evidence_dir.mkdir(parents=True, exist_ok=True)
        evidence = evidence_dir / "verify.txt"
        evidence.write_text("stub verifier evidence\n")
        return {
            "accepted": True,
            "rejection_reasons": [],
            "record": {"candidate_id": seed["candidate_id"], "verification": {"ufbt_build_succeeded": True}},
            "evidence": {"path": evidence.name, "sha256": hashlib.sha256(evidence.read_bytes()).hexdigest()},
        }
    monkeypatch.setattr(pipeline, "verify_candidate", verify)
    return {"tmp": tmp_path, "assignment": assignment_path, "candidates": candidates_path,
            "pin": pin_path, "manifest": manifest, "config": config_path,
            "run": run_dir, "calls": calls, "seed": original["seed"]}


def _review(case, verdict="accepted", reviewer="independent-reviewer"):
    # The contract binds review to canonical JSON of exact_answer_files.
    seed = case["seed"]
    answer_hash = hashlib.sha256(_json_bytes(seed["exact_answer_files"])).hexdigest()
    evidence = case["tmp"] / "review.txt"
    evidence.write_text("Independent review evidence for fixture.\n")
    receipt = {"candidate_id": seed["candidate_id"], "answer_sha256": answer_hash,
               "reviewer": reviewer, "verdict": verdict, "reasons": [],
               "evidence_path": "review.txt",
               "evidence_sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
               "source_binding": {path: seed["sha256_hashes"][path] for path in seed["source_paths"]}}
    (case["tmp"] / "reviews.jsonl").write_text(json.dumps(receipt) + "\n")
    return receipt


def test_generated_stage_resumes_without_regenerating_or_reverifying(case):
    first = pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    assert first["status"] == "generated"
    assert case["calls"] == []
    second = pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    assert second["status"] == "generated"
    assert case["calls"] == []
    completed = pipeline.run_pipeline(case["config"], case["run"])
    assert completed["status"] == "awaiting_review"
    assert case["calls"] == [case["seed"]["candidate_id"]]
    pipeline.run_pipeline(case["config"], case["run"])
    assert case["calls"] == [case["seed"]["candidate_id"]]


def test_no_release_before_review_and_review_is_bound_to_source_answer(case):
    assert pipeline.run_pipeline(case["config"], case["run"])["status"] == "awaiting_review"
    assert not (case["run"] / "release").exists()
    _review(case)
    assert pipeline.run_pipeline(case["config"], case["run"])["status"] == "complete"
    before = (case["run"] / "release" / "train.jsonl").read_bytes()
    receipt = json.loads((case["tmp"] / "reviews.jsonl").read_text())
    receipt["answer_sha256"] = "0" * 64
    (case["tmp"] / "reviews.jsonl").write_text(json.dumps(receipt) + "\n")
    with pytest.raises(pipeline.PipelineError):
        pipeline.run_pipeline(case["config"], case["run"])
    assert (case["run"] / "release" / "train.jsonl").read_bytes() == before


def test_rejected_candidate_is_retained_and_never_released(case):
    _review(case, verdict="rejected")
    result = pipeline.run_pipeline(case["config"], case["run"])
    assert result["status"] == "complete"
    release = case["run"] / "release"
    assert release.is_dir()
    assert (release / "rejected.jsonl").read_text().strip()
    assert not (release / "train.jsonl").read_text().strip()


@pytest.mark.parametrize("mutate", ["config", "assignment", "replay", "pin"])
def test_changed_frozen_input_is_refused_after_checkpoint(case, mutate):
    pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    target = {"config": case["config"], "assignment": case["assignment"],
              "replay": case["candidates"], "pin": case["pin"]}[mutate]
    target.write_text(target.read_text() + " ")
    with pytest.raises(pipeline.PipelineError):
        pipeline.run_pipeline(case["config"], case["run"])


def test_corrupted_completed_checkpoint_is_refused(case):
    pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    completed = list(case["run"].rglob("*.json"))
    checkpoint = case["run"] / "checkpoint.json"
    checkpoint.write_text("{corrupt")
    with pytest.raises(pipeline.PipelineError):
        pipeline.run_pipeline(case["config"], case["run"])


def test_unsafe_answer_path_is_rejected_before_verifier(case, monkeypatch):
    case["seed"]["exact_answer_files"] = {"../escape.c": "int main(void) { return 0; }"}
    row = json.loads(case["candidates"].read_text())
    row["seed"] = case["seed"]
    case["candidates"].write_text(json.dumps(row) + "\n")
    with pytest.raises(pipeline.PipelineError):
        pipeline.run_pipeline(case["config"], case["run"])
    assert case["calls"] == []
    assert not (case["tmp"].parent / "escape.c").exists()


def test_second_writer_is_rejected_while_first_holds_lock(case, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    original = pipeline.verify_candidate
    def blocking(seed, *, evidence_dir):
        entered.set()
        assert release.wait(5)
        return original(seed, evidence_dir=evidence_dir)
    monkeypatch.setattr(pipeline, "verify_candidate", blocking)
    error = []
    worker = threading.Thread(target=lambda: pipeline.run_pipeline(case["config"], case["run"]))
    worker.start()
    assert entered.wait(5), "first run did not enter verifier"
    try:
        with pytest.raises(pipeline.PipelineError):
            pipeline.run_pipeline(case["config"], case["run"])
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive()


def test_partial_release_publication_recovers_without_repeating_verification(case, monkeypatch):
    _review(case)
    # Exercise interruption at the public stage boundary and retry. The accepted
    # verifier result must be durable before publication starts.
    pipeline.run_pipeline(case["config"], case["run"], stop_after="verified")
    assert case["calls"] == [case["seed"]["candidate_id"]]
    original_publish = pipeline._publish
    def interrupted_publish(*args, **kwargs):
        raise OSError("simulated interruption during atomic publication")
    monkeypatch.setattr(pipeline, "_publish", interrupted_publish)
    with pytest.raises(OSError, match="simulated interruption"):
        pipeline.run_pipeline(case["config"], case["run"])
    assert not (case["run"] / "release").exists()
    monkeypatch.setattr(pipeline, "_publish", original_publish)
    result = pipeline.run_pipeline(case["config"], case["run"])
    assert result["status"] == "complete"
    assert case["calls"] == [case["seed"]["candidate_id"]]


@pytest.mark.parametrize("collision", ["family", "source", "answer"])
def test_cross_split_leakage_is_blocked_before_verification(case, collision):
    assignment = json.loads(case["assignment"].read_text())
    first_task = assignment["families"][0]
    second_task = copy.deepcopy(first_task)
    second_task.update(candidate_id="other", split="test")
    if collision != "family":
        second_task["family"] = "another_family"
    if collision == "source":
        second_task["sources"] = list(first_task["sources"])
    else:
        second_task["sources"] = ["furi/core/semaphore.h", "furi/core/semaphore.c"]
    assignment["families"].append(second_task)
    case["assignment"].write_text(json.dumps(assignment))

    rows = [json.loads(case["candidates"].read_text())]
    duplicate = copy.deepcopy(rows[0])
    duplicate["seed"]["candidate_id"] = "other"
    duplicate["seed"]["task_family"] = second_task["family"]
    duplicate["seed"]["source_paths"] = second_task["sources"]
    if second_task["sources"] != rows[0]["seed"]["source_paths"]:
        records = [json.loads(line) for line in (ROOT / "data/corpus/manifest.jsonl").read_text().splitlines()]
        by_path = {record["source_path"]: record for record in records}
        duplicate["seed"]["sha256_hashes"] = {p: by_path[p]["sha256"] for p in second_task["sources"]}
        duplicate["seed"]["git_blob_shas"] = {p: by_path[p]["git_blob_sha"] for p in second_task["sources"]}
    duplicate["split"] = "test"
    if collision != "answer":
        # Avoid unrelated answer collisions for family/source checks.
        duplicate["seed"]["exact_answer_files"] = {"main.c": "int different(void) { return 9; }\n"}
    case["candidates"].write_text("\n".join(json.dumps(row) for row in (rows[0], duplicate)) + "\n")
    with pytest.raises(pipeline.PipelineError, match="(?i)(split|leak|cross)"):
        pipeline.run_pipeline(case["config"], case["run"])
    assert case["calls"] == []


def test_prior_export_cross_split_source_leakage_is_blocked(case):
    prior = case["tmp"] / "prior"
    prior.mkdir()
    prior_row = {
        "split": "test", "task_family": "prior_family",
        "messages": [{"role": "user", "content": "A wholly different instruction."},
                     {"role": "assistant", "content": "int other(void) { return 1; }\n"}],
        "metadata": {"source_paths": case["seed"]["source_paths"],
                     "source_sha256": case["seed"]["sha256_hashes"],
                     "code_hash": "different-answer-hash"},
    }
    (prior / "train.jsonl").write_text(json.dumps(prior_row) + "\n")
    config = json.loads(case["config"].read_text())
    config["prior_exports"] = ["prior"]
    case["config"].write_text(json.dumps(config))
    with pytest.raises(pipeline.PipelineError, match="(?i)(prior|leak|cross)"):
        pipeline.run_pipeline(case["config"], case["run"])
    assert case["calls"] == []


def test_generated_checkpoint_output_tampering_is_refused(case):
    pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    generated = case["run"] / "generated" / f"{case['seed']['candidate_id']}.json"
    generated.write_text(generated.read_text() + " ")
    with pytest.raises(pipeline.PipelineError, match="(?i)(corrupt|checkpoint|digest|hash)"):
        pipeline.run_pipeline(case["config"], case["run"])


def test_applied_review_evidence_tampering_is_refused(case):
    _review(case)
    pipeline.run_pipeline(case["config"], case["run"])
    evidence = case["tmp"] / "review.txt"
    evidence.write_text("tampered review evidence\n")
    with pytest.raises(pipeline.PipelineError, match="(?i)(review|evidence|hash|changed)"):
        pipeline.run_pipeline(case["config"], case["run"])


@pytest.mark.parametrize("reserved", ["symbol", "path"])
def test_held_out_symbol_or_path_is_blocked_before_verification(case, reserved):
    seed = copy.deepcopy(case["seed"])
    if reserved == "symbol":
        seed["exact_answer_files"]["main.c"] += "\nvoid contamination(void) { storage_file_write(); }\n"
    else:
        path = "applications/examples/example_apps_data/README.md"
        record = next(json.loads(line) for line in (ROOT / "data/corpus/manifest.jsonl").read_text().splitlines()
                      if json.loads(line).get("source_path") == path)
        seed["source_paths"] = [path]
        seed["sha256_hashes"] = {path: record["sha256"]}
        seed["git_blob_shas"] = {path: record["git_blob_sha"]}
        assignment = json.loads(case["assignment"].read_text())
        assignment["families"][0]["sources"] = [path]
        case["assignment"].write_text(json.dumps(assignment))
    row = json.loads(case["candidates"].read_text())
    row["seed"] = seed
    case["candidates"].write_text(json.dumps(row) + "\n")
    with pytest.raises(pipeline.PipelineError, match="(?i)(held.out|reserved|leak)"):
        pipeline.run_pipeline(case["config"], case["run"])
    assert case["calls"] == []


class _HttpResponse:
    def __init__(self, body):
        self.body = body
    def read(self):
        return self.body
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False


def _ollama_case(case, monkeypatch, *, malformed=False):
    config = json.loads(case["config"].read_text())
    config["generation"] = {"mode": "ollama", "model": "llama3.2:3b", "model_digest": "a" * 64,
                            "base_url": "http://localhost:11434", "temperature": 0,
                            "max_output_tokens": 8192}
    case["config"].write_text(json.dumps(config))
    digest = "a" * 64
    call_counts = {"tags": 0, "generate": 0}
    captured = {"prompt": ""}
    def fake_urlopen(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        if url.endswith("/api/tags"):
            call_counts["tags"] += 1
            return _HttpResponse(json.dumps({"models": [{"name": "llama3.2:3b", "model": "llama3.2:3b", "digest": digest}]}).encode())
        assert url.endswith("/api/generate")
        call_counts["generate"] += 1
        payload = json.loads(request.data)
        captured["prompt"] = payload["prompt"]
        result = "not a JSON object" if malformed else json.dumps({"exact_answer_files": {"main.c": "int main(void) { return 0; }\n"}, "architectural_explanation": "Use a complete entry point."})
        return _HttpResponse(json.dumps({"model": "llama3.2:3b", "response": result, "done": True}).encode())
    monkeypatch.setattr(pipeline.urllib.request, "urlopen", fake_urlopen)
    return call_counts, captured, digest


def test_offline_ollama_uses_pinned_source_and_records_model_digest(case, monkeypatch):
    counts, captured, digest = _ollama_case(case, monkeypatch)
    result = pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    assert result["status"] == "generated"
    source_text = (ROOT / "Momentum-Firmware" / case["seed"]["source_paths"][0]).read_text()
    assert json.dumps(source_text, ensure_ascii=False)[1:-1] in captured["prompt"]
    assert counts["generate"] == 1
    cp = json.loads((case["run"] / "checkpoint.json").read_text())
    generator = cp["candidates"][case["seed"]["candidate_id"]]["generated"]["generator"]
    assert generator["model"] == "llama3.2:3b"
    assert generator["model_digest"] == digest


def test_offline_ollama_retains_malformed_raw_response_and_does_not_retry_model(case, monkeypatch):
    counts, _, _ = _ollama_case(case, monkeypatch, malformed=True)
    with pytest.raises(pipeline.PipelineError, match="(?i)(exact_answer_files|JSON|model)"):
        pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    raw = case["run"] / "raw" / f"{case['seed']['candidate_id']}.json"
    assert raw.is_file()
    first = raw.read_bytes()
    assert b"not a JSON object" in first
    assert counts["generate"] == 1
    with pytest.raises(pipeline.PipelineError, match="(?i)(exact_answer_files|JSON|model)"):
        pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    assert raw.read_bytes() == first
    assert counts["generate"] == 1


def test_offline_ollama_requires_exact_model_digest_before_generation(case, monkeypatch):
    counts, _, _ = _ollama_case(case, monkeypatch)
    def missing_digest(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        if url.endswith("/api/tags"):
            return _HttpResponse(json.dumps({"models": [{"name": "llama3.2:3b", "model": "llama3.2:3b"}]}).encode())
        counts["generate"] += 1
        raise AssertionError("generation must not start without a pinned model digest")
    monkeypatch.setattr(pipeline.urllib.request, "urlopen", missing_digest)
    with pytest.raises(pipeline.PipelineError, match="(?i)(digest|model)"):
        pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    assert counts["generate"] == 0


def test_offline_ollama_rejects_changed_model_digest(case, monkeypatch):
    counts, _, _ = _ollama_case(case, monkeypatch)
    config = json.loads(case["config"].read_text())
    config["generation"]["model_digest"] = "b" * 64
    case["config"].write_text(json.dumps(config))
    with pytest.raises(pipeline.PipelineError, match="(?i)(digest|changed|configured)"):
        pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    assert counts["generate"] == 0


def test_default_verifier_build_uses_pinned_shared_ufbt_state(case, tmp_path, monkeypatch):
    monkeypatch.undo()  # Remove the fixture’s injected verifier; exercise the real wrapper.
    from flipperdev.verification.ufbt_env import DEFAULT_UFBT_STATE_DIR

    class _Record:
        def model_dump(self, mode="json"):
            return {"accepted": True, "rejection_reasons": [],
                    "verification": {"ufbt_build_ran": False, "ufbt_build_succeeded": False}}

    monkeypatch.setattr(pipeline, "verify_and_build_candidate_record",
                        lambda *args, **kwargs: _Record())
    observed = {}
    def fake_build(workspace, *, state_dir):
        observed["workspace"] = workspace
        observed["state_dir"] = state_dir
        return {"success": True, "compiler_output_tail": "mocked build", "fap_artifacts": []}
    monkeypatch.setattr(pipeline, "run_isolated_ufbt_build", fake_build)
    seed = copy.deepcopy(case["seed"])
    seed["exact_answer_files"] = {"application.fam": "App(appid='test', name='Test', apptype=FlipperAppType.EXTERNAL, entry_point='app_main')\n",
                                  "main.c": "int app_main(void) { return 0; }\n"}
    assert "application.fam" in seed["exact_answer_files"]
    assert any(name.endswith((".c", ".h")) for name in seed["exact_answer_files"])
    result = pipeline.verify_candidate(seed, evidence_dir=tmp_path / "evidence")
    assert result["accepted"] is True
    assert observed["state_dir"] == DEFAULT_UFBT_STATE_DIR
    assert observed["state_dir"].is_dir()


def test_live_ollama_response_is_checked_against_prior_export_answer_digest(case, monkeypatch):
    counts, _, _ = _ollama_case(case, monkeypatch)
    prior = case["tmp"] / "prior"
    prior.mkdir()
    answer = {"main.c": "int main(void) { return 0; }\n"}
    prior_row = {
        "split": "test", "task_family": "unrelated_family",
        "messages": [{"role": "user", "content": "An unrelated task instruction."},
                     {"role": "assistant", "content": answer["main.c"]}],
        "metadata": {"source_paths": ["furi/core/semaphore.c"],
                     "source_sha256": {}, "code_hash": pipeline._code_digest(answer)},
    }
    (prior / "test.jsonl").write_text(json.dumps(prior_row) + "\n")
    config = json.loads(case["config"].read_text())
    config["prior_exports"] = ["prior"]
    case["config"].write_text(json.dumps(config))
    with pytest.raises(pipeline.PipelineError, match="(?i)(prior|leak|cross|answer)"):
        pipeline.run_pipeline(case["config"], case["run"])
    assert counts["generate"] == 1
    assert case["calls"] == []


def test_prior_snapshot_paths_are_namespaced_and_frozen(case):
    first, second = case["tmp"] / "prior-one", case["tmp"] / "prior-two"
    first.mkdir(); second.mkdir()
    for directory, cid in ((first, "prior-one"), (second, "prior-two")):
        (directory / "manifest.jsonl").write_text(json.dumps({"candidate_id": cid, "split": "train"}) + "\n")
    config = json.loads(case["config"].read_text())
    config["prior_exports"] = ["prior-one", "prior-two"]
    case["config"].write_text(json.dumps(config))
    pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")
    checkpoint = json.loads((case["run"] / "checkpoint.json").read_text())
    prior_keys = [key for key in checkpoint["inputs"] if key.startswith("prior:")]
    assert len(prior_keys) == 2
    assert len(set(prior_keys)) == 2
    (second / "manifest.jsonl").write_text(json.dumps({"candidate_id": "prior-two-changed", "split": "train"}) + "\n")
    with pytest.raises(pipeline.PipelineError, match="(?i)(frozen|changed|input)"):
        pipeline.run_pipeline(case["config"], case["run"], stop_after="generated")


def test_volatile_fap_hashes_stay_in_run_evidence_not_deterministic_release(case, monkeypatch):
    _review(case)
    artifact = {"bytes": b"compiled artifact build A"}
    def verifier(seed, *, evidence_dir):
        evidence_dir.mkdir(parents=True, exist_ok=True)
        raw = artifact["bytes"]
        digest = hashlib.sha256(raw).hexdigest()
        (evidence_dir / "candidate.fap").write_bytes(raw)
        fap = {"rel_path": "candidate.fap", "sha256": digest, "size_bytes": len(raw)}
        record = {"candidate_id": seed["candidate_id"], "accepted": True,
                  "rejection_reasons": [], "verification": {"ufbt_build_ran": True,
                  "ufbt_build_succeeded": True, "fap_artifacts": [fap]}}
        return {"accepted": True, "rejection_reasons": [], "record": record,
                "evidence": {"fap_artifacts": [fap]}}
    monkeypatch.setattr(pipeline, "verify_candidate", verifier)

    runs = [case["tmp"] / "artifact-run-a", case["tmp"] / "artifact-run-b"]
    expected_artifact_bytes = [b"compiled artifact build A", b"compiled artifact build B"]
    for run_dir, raw in zip(runs, expected_artifact_bytes):
        artifact["bytes"] = raw
        assert pipeline.run_pipeline(case["config"], run_dir, stop_after="verified")["status"] == "verified"
        assert pipeline.run_pipeline(case["config"], run_dir)["status"] == "complete"

    def tree_hashes(root):
        return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(root.rglob("*")) if p.is_file()}
    assert tree_hashes(runs[0] / "release") == tree_hashes(runs[1] / "release")

    cid = case["seed"]["candidate_id"]
    verified = [json.loads((run / "verified" / f"{cid}.json").read_text()) for run in runs]
    verified_hashes = [record["verification"]["fap_artifacts"][0]["sha256"] for record in verified]
    assert verified_hashes == [hashlib.sha256(raw).hexdigest() for raw in expected_artifact_bytes]
    assert verified_hashes[0] != verified_hashes[1]
    evidence_hashes = []
    for run, raw in zip(runs, expected_artifact_bytes):
        evidence_dir = run / "evidence" / cid
        assert (evidence_dir / "candidate.fap").read_bytes() == raw
        evidence = json.loads((evidence_dir / "verification_evidence.json").read_text())
        evidence_hashes.append(evidence["fap_artifacts"][0]["sha256"])
    assert evidence_hashes == verified_hashes
