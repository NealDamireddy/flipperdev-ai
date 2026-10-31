"""Regression checks for benchmark isolation, stage independence and safe extraction."""
import json
from types import SimpleNamespace

import pytest

from flipperdev.evaluation import scaffolded_baseline as v2
from flipperdev.evaluation.four_pillars import MODEL, OUTPUT_RULE, digest
from tools.run_current_checkpoint_baseline import validate_requests


SOURCE = '#include <furi.h>\nint32_t baseline_app(void* context) { UNUSED(context); return 0; }\n'


def original_requests():
    result = []
    for i in range(8):
        for arm in ("no_rag", "with_rag"):
            messages = [{"role": "system", "content": "Shared rules.\n" + OUTPUT_RULE},
                        {"role": "user", "content": f"Task {i}. Return main.c and application.fam."}]
            if arm == "with_rag":
                messages.append({"role": "user", "content": "READ-ONLY RETRIEVED EVIDENCE"})
            request = {"request_id": f"task_{i}:{arm}", "task_id": f"task_{i}", "arm": arm,
                       "model_resource": MODEL, "messages": messages,
                       "generation_config": {"temperature": 0.0, "max_output_tokens": 4096}}
            request["request_sha256"] = digest(request)
            result.append(request)
    return result


def prepared_requests():
    return [v2.make_request(r, v2.make_scaffold(r)) for r in original_requests()]


@pytest.fixture
def fake_tools(monkeypatch):
    calls = []

    def build(workspace):
        calls.append(workspace)
        assert (workspace / "application.fam").read_text().startswith("App(")
        return {"success": True, "warning_count": 0}

    monkeypatch.setattr(v2, "run_isolated_ufbt_build", build)
    monkeypatch.setattr(v2, "analyze_workspace_resources", lambda _: SimpleNamespace(
        model_dump=lambda **_: {"passed_under_assumptions": True}))
    oracle = SimpleNamespace(audit_c_code_api_calls=lambda _: {"unavailable_api_count": 0})
    return calls, oracle


def response(text=None, **updates):
    return {"request_id": "task_0:no_rag", "assistant_text": text or f'### `main.c`\n```c\n{SOURCE}```\n',
            "finish_reason": "stop", **updates}


def test_scaffolds_and_task_context_are_identical_between_arms_without_mutating_v1():
    original = original_requests()
    before = json.dumps(original, sort_keys=True)
    requests = [v2.make_request(r, v2.make_scaffold(r)) for r in original]
    assert len(validate_requests(requests, digest(requests))) == 16
    assert json.dumps(original, sort_keys=True) == before
    for old, new in zip(original, requests):
        assert new["messages"][1:] == old["messages"][1:]
        assert new["generation_config"] == old["generation_config"]
        assert new["scaffold"]["application.fam"] in new["messages"][0]["content"]
        assert new["request_sha256"] != old["request_sha256"]
        assert "Return only one complete file" in new["messages"][0]["content"]


def test_repair_manifest_is_preserved_byte_for_byte_without_using_gold():
    request = original_requests()[0]
    manifest = 'App(appid="repair", apptype=FlipperAppType.EXTERNAL, entry_point="original_main")\n'
    request["messages"][1]["content"] += f'\n\nInitial file `application.fam`:\n```\n{manifest}\n```'
    request["exact_answer_files"] = {"application.fam": "SECRET GOLD ANSWER"}
    scaffold = v2.make_scaffold(request)
    assert scaffold["application.fam"] == manifest
    assert scaffold["entry_point"] == "original_main"
    assert scaffold["origin"] == "preserved_initial_manifest"


@pytest.mark.parametrize("change", ["scaffold", "digest", "version", "missing_prompt"])
def test_runner_rejects_invalid_scaffold_pairs_even_with_rehashed_requests(change):
    requests = prepared_requests()
    if change == "scaffold":
        requests[1]["scaffold"]["entry_point"] = "different"
    elif change == "digest":
        for r in requests[:2]:
            r["scaffold"]["sha256"] = "bad"
    elif change == "version":
        requests[1]["experiment_version"] = "four_pillars_diagnostic_v1"
    else:
        for r in requests[:2]:
            r["messages"][0]["content"] = "No scaffold here"
    for r in requests:
        r["request_sha256"] = digest({k: v for k, v in r.items() if k != "request_sha256"})
    with pytest.raises(ValueError):
        validate_requests(requests, digest(requests))


@pytest.mark.parametrize("manifest,syntax,profile", [
    ('{"entry_point":"baseline_app"}', "fail", "blocked"),
    ('App(appid="x", apptype=FlipperAppType.MENUEXTERNAL, entry_point="baseline_app")', "pass", "fail"),
    ('App(appid="x", apptype=FlipperAppType.EXTERNAL, entry_point="baseline_app", fap_icon="missing.png")', "pass", "fail"),
    ('App(appid="x", apptype=FlipperAppType.EXTERNAL, entry_point="baseline_app")', "pass", "pass"),
])
def test_language_validity_is_distinct_from_experiment_compatibility(manifest, syntax, profile):
    stages, _ = v2.inspect_manifest(manifest)
    assert stages["manifest_syntax"]["status"] == syntax
    assert stages["manifest_profile"]["status"] == profile


def test_manifest_code_is_parsed_without_execution(tmp_path):
    marker = tmp_path / "must_not_exist"
    stages, _ = v2.inspect_manifest(f'__import__("pathlib").Path({str(marker)!r}).touch()')
    assert stages["manifest_syntax"]["status"] == "fail"
    assert not marker.exists()


@pytest.mark.parametrize("source", [
    SOURCE.replace("baseline_app", "wrong_name"),
    SOURCE.replace("int32_t", "void"),
    SOURCE.replace("void* context", "int context"),
    SOURCE.replace("int32_t", "static int32_t"),
    SOURCE + SOURCE,
    '// int32_t baseline_app(void* p) { return 0; }\n',
])
def test_entry_point_requires_a_unique_external_definition_with_correct_signature(source):
    assert v2.inspect_entry_point(source, "baseline_app")["status"] == "fail"


def test_bad_model_manifest_does_not_mask_c_compilation_or_count_as_a_pass(tmp_path, fake_tools):
    calls, oracle = fake_tools
    text = '### `application.fam`\n```json\n{"entry_point":"x"}\n```\n' + response()["assistant_text"]
    scaffold = v2.make_scaffold(original_requests()[0])
    result = v2.evaluate_response(response(text), scaffold, tmp_path / "workspace", oracle)
    assert result["stages"]["response_format"]["status"] == "fail"
    assert result["unrequested_manifest_diagnostic"]["manifest_syntax"]["status"] == "fail"
    assert result["stages"]["compilation"]["status"] == "pass"
    assert len(calls) == 1
    assert not result["build_and_static_checks_passed"]
    assert (calls[0] / "main.c").read_text() == SOURCE


def test_format_failure_keeps_recoverable_source_diagnostic_separate(tmp_path, fake_tools):
    _, oracle = fake_tools
    text = f'```main.c\n{SOURCE}```\n'
    result = v2.evaluate_response(response(text), v2.make_scaffold(original_requests()[0]), tmp_path / "w", oracle)
    assert result["stages"]["response_format"]["status"] == "fail"
    assert result["diagnostic_build_success"]
    assert not result["build_and_static_checks_passed"]


@pytest.mark.parametrize("text", [
    '### `main.c`\n```c\n' + SOURCE,
    response()["assistant_text"] * 2,
    '### `../main.c`\n```c\n' + SOURCE + '```\n',
])
def test_ambiguous_unclosed_or_unsafe_files_never_compile(tmp_path, fake_tools, text):
    calls, oracle = fake_tools
    result = v2.evaluate_response(response(text), v2.make_scaffold(original_requests()[0]), tmp_path / "w", oracle)
    assert result["stages"]["compilation"]["status"] == "blocked"
    assert not calls
    assert result["stages"]["manifest_syntax"]["status"] == "pass"


def test_correct_source_passes_stages_but_does_not_claim_behavior(tmp_path, fake_tools):
    _, oracle = fake_tools
    result = v2.evaluate_response(response(), v2.make_scaffold(original_requests()[0]), tmp_path / "w", oracle)
    assert result["build_and_static_checks_passed"]
    assert result["manifest_owner"] == "harness"
    assert result["behavioral_correctness"] == "not_executed"


def test_staged_scorer_rejects_v1_before_writing(tmp_path):
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"version": "four_pillars_diagnostic_v1"}))
    before = baseline.read_bytes()
    with pytest.raises(ValueError, match="v1 is immutable"):
        v2.score_responses(tmp_path, tmp_path / "missing.jsonl")
    assert baseline.read_bytes() == before
    assert list(tmp_path.iterdir()) == [baseline]


def test_scorer_rejects_old_receipts_before_any_build(tmp_path, fake_tools):
    calls, _ = fake_tools
    requests = prepared_requests()
    v2.write_json(tmp_path / "baseline.json", {"version": v2.VERSION, "requests_sha256": digest(requests)})
    (tmp_path / "requests.jsonl").write_text("\n".join(json.dumps(r) for r in requests))
    old = original_requests()[0]
    path = tmp_path / "responses.jsonl"
    path.write_text(json.dumps(response(request_sha256=old["request_sha256"], model_resource=MODEL)))
    with pytest.raises(ValueError, match="Wrong request"):
        v2.score_responses(tmp_path, path)
    assert not calls
    assert not (tmp_path / "staged_generations").exists()


def write_run(tmp_path):
    requests = prepared_requests()
    v2.write_json(tmp_path / "baseline.json", {"version": v2.VERSION, "requests_sha256": digest(requests),
        "scaffolds": {r["task_id"]: r["scaffold"] for r in requests},
        "checkpoint_manifest_sha256": "expected-checkpoint"})
    (tmp_path / "requests.jsonl").write_text("\n".join(json.dumps(r) for r in requests))
    return requests


def receipts_for(requests):
    return [response(request_id=r["request_id"], model_resource=MODEL,
                     request_sha256=r["request_sha256"], checkpoint_manifest_sha256="expected-checkpoint")
            for r in requests]


def test_stage_counts_and_content_cache_do_not_inflate_strict_success(tmp_path, fake_tools, monkeypatch):
    calls, oracle = fake_tools
    monkeypatch.setattr(v2, "SdkSymbolOracle", lambda: oracle)
    requests = write_run(tmp_path)
    receipts = receipts_for(requests[:2])
    receipts[1]["assistant_text"] = f'```main.c\n{SOURCE}```\n'
    path = tmp_path / "responses.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in receipts))
    summary = v2.score_responses(tmp_path, path)
    assert not summary["complete"]
    assert len(summary["pending_request_ids"]) == 14
    assert summary["no_rag"]["build_and_static_passes"] == 1
    assert summary["with_rag"]["build_and_static_passes"] == 0
    assert summary["with_rag"]["diagnostic_build_successes"] == 1
    assert summary["with_rag"]["stages"]["response_format"] == {"pass": 0, "fail": 1, "blocked": 0}
    assert summary["with_rag"]["stages"]["compilation"] == {"pass": 1, "fail": 0, "blocked": 0}
    assert len(calls) == 2
    assert v2.score_responses(tmp_path, path) == summary
    assert len(calls) == 2


@pytest.mark.parametrize("change", ["checkpoint", "duplicate", "unknown", "scaffold"])
def test_all_receipts_are_validated_before_any_workspace_is_created(tmp_path, fake_tools, change):
    calls, _ = fake_tools
    requests = write_run(tmp_path)
    receipts = receipts_for(requests[:2])
    if change == "checkpoint":
        receipts[1]["checkpoint_manifest_sha256"] = "wrong"
    elif change == "duplicate":
        receipts[1] = receipts[0]
    elif change == "unknown":
        receipts[1]["request_id"] = "unknown:no_rag"
    else:
        manifest = json.loads((tmp_path / "baseline.json").read_text())
        manifest["scaffolds"]["task_0"]["origin"] = "tampered"
        v2.write_json(tmp_path / "baseline.json", manifest)
    path = tmp_path / "responses.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in receipts))
    with pytest.raises(ValueError):
        v2.score_responses(tmp_path, path)
    assert not calls
    assert not (tmp_path / "staged_generations").exists()


def test_api_failure_is_reported_even_when_compiler_passes(tmp_path, fake_tools):
    _, _ = fake_tools
    oracle = SimpleNamespace(audit_c_code_api_calls=lambda _: {"unavailable_api_count": 1})
    result = v2.evaluate_response(response(), v2.make_scaffold(original_requests()[0]), tmp_path / "w", oracle)
    assert result["stages"]["api_names"]["status"] == "fail"
    assert result["stages"]["compilation"]["status"] == "pass"
    assert not result["build_and_static_checks_passed"]
