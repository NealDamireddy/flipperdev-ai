"""Tests for evidence loss and paired-experiment integrity, without model calls."""
import json
from dataclasses import replace
from pathlib import Path

import pytest

from flipperdev.evaluation.four_pillars import (
    MODEL, definition_coverage, digest, make_messages, parse_files, score_responses,
)
from flipperdev.rag.lexical_index import RetrievedHit


def hit() -> RetrievedHit:
    return RetrievedHit(
        chunk_id="test_decl", score=1, rank=1, retrieval_channel="fixture",
        source_path="furi/core/test.h", repo_key="momentum", git_commit="a" * 40,
        firmware_flavor="momentum", is_ofw_backfill=False, bucket="B",
        source_type="api_header", chunk_kind="c_function_decl", start_line=1, end_line=2,
        primary_symbol="furi_test", defined_symbols=["furi_test"],
        signature="void furi_test(int value)", doxygen_comment=None,
        export_status="exported", header_exported_in_sdk=True,
        resolution_status="resolved_unique", declaration_refs=[],
        implementation_refs=["furi/core/test.c:L1-L8"], usage_example_refs=[],
        content="/** Required constraint. */\nvoid furi_test(int value);",
    )


def test_context_references_and_truncated_declarations_do_not_receive_credit():
    h = hit()
    assert definition_coverage([h], ["furi_test"])["complete"]
    for text in ("furi_test furi/core/test.h:L1-L2", h.content[:30]):
        result = definition_coverage([h], ["furi_test"], {h.chunk_id: text})
        assert result["missing"] == ["furi_test"]
    assert definition_coverage([h], ["furi_test"], {h.chunk_id: h.content})["complete"]
    wrong = replace(h, primary_symbol="furi_other", defined_symbols=["furi_other"])
    assert not definition_coverage([wrong], ["furi_test"])["complete"]


def test_reference_answers_and_labels_never_enter_model_requests():
    row = {"candidate_id": "fixture", "developer_prompt": "Implement a task.",
           "chatml_messages": [{"role": "system", "content": "Shared rules."},
                               {"role": "assistant", "content": "SECRET GOLD ANSWER"}],
           "exact_answer_files": {"main.c": "SECRET GOLD ANSWER"},
           "initial_broken_files": {"main.c": "INITIAL BROKEN FILE"}}
    no_rag = make_messages(row)
    rag = make_messages(row, "RETRIEVED REFERENCE")
    assert rag[:2] == no_rag
    assert len(no_rag) == 2 and len(rag) == 3
    assert "SECRET GOLD ANSWER" not in json.dumps(rag)
    assert "INITIAL BROKEN FILE" in no_rag[1]["content"]


def test_parser_rejects_missing_duplicate_or_unsafe_output_files():
    good = '### `application.fam`\n```python\nApp()\n```\n\n### `main.c`\n```c\nint main(void) {return 0;}\n```\n'
    assert set(parse_files(good)) == {"main.c", "application.fam"}
    for bad in (good.split("### `main.c`")[0], good + good,
                good.replace("main.c", "../main.c")):
        with pytest.raises(ValueError):
            parse_files(bad)


def frozen_run(tmp_path: Path):
    req = {"request_id": "task:no_rag", "task_id": "task", "arm": "no_rag",
           "model_resource": MODEL, "messages": []}
    req["request_sha256"] = digest(req)
    (tmp_path / "requests.jsonl").write_text(json.dumps(req) + "\n")
    (tmp_path / "baseline.json").write_text(json.dumps({"requests_sha256": digest([req])}))
    return req


@pytest.mark.parametrize("change", ["model", "digest", "duplicate", "unknown"])
def test_wrong_model_stale_or_duplicate_receipts_are_rejected_before_scoring(tmp_path, change):
    req = frozen_run(tmp_path)
    resp = {"request_id": req["request_id"], "model_resource": MODEL,
            "request_sha256": req["request_sha256"], "assistant_text": "fixture"}
    if change == "model": resp["model_resource"] = "another-model"
    if change == "digest": resp["request_sha256"] = "stale"
    if change == "unknown": resp["request_id"] = "unknown"
    receipts = [resp, resp] if change == "duplicate" else [resp]
    path = tmp_path / "responses.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in receipts))
    with pytest.raises(ValueError):
        score_responses(tmp_path, path)
    assert not (tmp_path / "generations").exists()


def test_mutating_frozen_requests_is_rejected(tmp_path):
    frozen_run(tmp_path)
    with (tmp_path / "requests.jsonl").open("a") as f:
        f.write('{"request_id":"injected"}\n')
    responses = tmp_path / "responses.jsonl"
    responses.write_text("")
    with pytest.raises(ValueError, match="Frozen"):
        score_responses(tmp_path, responses)
