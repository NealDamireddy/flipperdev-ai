"""Milestone 4 Verification Suite: Held-Out Task Set, Family Separation, SDK Oracle, and Config A/B Scorecard."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from flipperdev.evaluation.held_out_benchmark import (
    DEFAULT_M4_SCORECARD_PATH,
    HELD_OUT_BENCHMARK_VERSION,
    HELD_OUT_TASK_FAMILIES,
    HELD_OUT_TASKS,
    SdkSymbolOracle,
    check_candidate_against_held_out_families,
    verify_held_out_task_feasibility,
)
from flipperdev.harness.agent_loop import (
    CodingTaskSpec,
    evaluate_workspace_verification,
    extract_non_comment_c_identifiers,
    get_system_prompt,
)
from flipperdev.harness.model_contract import NormalizedToolCall
from flipperdev.harness.sandbox_tools import HarnessToolExecutor, PermissionStatus


def test_held_out_task_families_and_contamination_guard() -> None:
    """Verify held-out tasks have distinct families and contamination guard blocks family/path/symbol leaks."""
    assert len(HELD_OUT_TASKS) == 5
    seen_ids: set[str] = set()
    seen_families: set[str] = set()
    for td in HELD_OUT_TASKS:
        assert td.spec.task_id not in seen_ids
        seen_ids.add(td.spec.task_id)
        assert td.spec.task_family in HELD_OUT_TASK_FAMILIES
        seen_families.add(td.spec.task_family)

    assert len(seen_families) == 5

    # 1. Direct family match must be rejected
    ok_fam, reasons_fam = check_candidate_against_held_out_families(
        "eval_family_notification_vibro_led",
        ["applications/examples/example_number_input/example_number_input.c"],
    )
    assert ok_fam is False
    assert any("EVAL_FAMILY_CONTAMINATION" in r for r in reasons_fam)

    # 2. Reserved path prefix match must be rejected even under a different family name
    ok_path, reasons_path = check_candidate_against_held_out_families(
        "train_family_custom_storage",
        ["applications/examples/example_apps_data/example_apps_data.c"],
    )
    assert ok_path is False
    assert any("EVAL_PATH_CONTAMINATION" in r for r in reasons_path)

    # 3. Reserved symbol pair overlap must be rejected
    ok_sym, reasons_sym = check_candidate_against_held_out_families(
        "train_family_custom_dialog",
        ["applications/main/custom/custom.c"],
        referenced_symbols=["dialog_ex_alloc", "dialog_ex_set_header"],
    )
    assert ok_sym is False
    assert any("EVAL_SYMBOL_CONTAMINATION" in r for r in reasons_sym)

    # 4. Clean training candidate is accepted
    ok_clean, reasons_clean = check_candidate_against_held_out_families(
        "train_family_number_input",
        ["applications/examples/example_number_input/example_number_input.c"],
        referenced_symbols=["number_input_alloc", "number_input_free"],
    )
    assert ok_clean is True
    assert reasons_clean == []


def test_ast_identifier_extraction_ignores_comments_and_enforces_forbidden_symbols() -> None:
    """Verify comment-stuffed symbols do not pass required_c_symbols and forbidden_c_symbols are caught."""
    c_code = """
    // furi_stream_buffer_alloc furi_stream_buffer_free
    /* dialog_ex_set_header */
    int32_t sample_app(void* p) {
        storage_dir_rewind(p);
        return 0;
    }
    """
    idents = extract_non_comment_c_identifiers(c_code)
    assert "sample_app" in idents
    assert "storage_dir_rewind" in idents
    assert "furi_stream_buffer_alloc" not in idents
    assert "dialog_ex_set_header" not in idents

    spec = CodingTaskSpec(
        task_id="test_ast_check",
        title="Test AST symbol check",
        task_kind="repair",
        task_family="test_family",
        user_prompt="Test",
        required_files=["application.fam", "sample.c"],
        required_c_symbols=["sample_app", "furi_stream_buffer_alloc"],
        forbidden_c_symbols=["storage_dir_rewind"],
    )
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp)
        ex = HarnessToolExecutor(ws)
        try:
            ex.sandbox.write_file("application.fam", 'App(appid="t", apptype=FlipperAppType.EXTERNAL)\n')
            ex.sandbox.write_file("sample.c", c_code)
            snap, _ = evaluate_workspace_verification(spec, ex, force_compile_if_stale=False)
            assert snap.verified_pass is False
            assert "furi_stream_buffer_alloc" in snap.missing_required_symbols
            assert "storage_dir_rewind" in snap.forbidden_symbols_present
        finally:
            ex.close()


@pytest.mark.corpus
def test_sdk_symbol_oracle_detects_private_and_hallucinated_apis() -> None:
    """Verify SdkSymbolOracle distinguishes exported, private, and hallucinated Flipper SDK calls."""
    oracle = SdkSymbolOracle()
    c_sample = """
    #include <furi.h>
    static void local_helper(void) {}
    int32_t app_main(void* p) {
        UNUSED(p);
        local_helper();
        furi_record_open(RECORD_GUI);
        dialog_ex_set_title(NULL, "bad");
        furi_timer_invented_api(123);
        storage_dir_rewind(NULL);
        furi_record_close(RECORD_GUI);
        return 0;
    }
    """
    audit = oracle.audit_c_code_api_calls(c_sample)
    assert "furi_record_open" in audit["exported_sdk_calls"]
    assert "UNUSED" in audit["exported_sdk_calls"]
    assert "local_helper" not in audit["unavailable_api_calls"]
    assert audit["private_sdk_calls"] == ["storage_dir_rewind"]
    assert sorted(audit["hallucinated_sdk_calls"]) == ["dialog_ex_set_title", "furi_timer_invented_api"]
    assert audit["unavailable_api_count"] == 3


def test_config_a_disables_rag_tools_while_config_b_enables_them() -> None:
    """Verify Configuration A (enable_rag=False) removes and blocks RAG tools while Config B permits them."""
    tools_a = [t.name for t in HarnessToolExecutor.get_tool_specs(enable_rag=False)]
    tools_b = [t.name for t in HarnessToolExecutor.get_tool_specs(enable_rag=True)]

    assert "search_api_symbols" not in tools_a
    assert "search_firmware_docs" not in tools_a
    assert len(tools_a) == 5

    assert "search_api_symbols" in tools_b
    assert "search_firmware_docs" in tools_b
    assert len(tools_b) == 7

    assert "search_api_symbols" not in get_system_prompt(enable_rag=False)
    assert "search_api_symbols" in get_system_prompt(enable_rag=True)

    with tempfile.TemporaryDirectory() as tmp:
        ex_a = HarnessToolExecutor(Path(tmp), enable_rag=False)
        try:
            receipt = ex_a.execute_tool_call(
                NormalizedToolCall(
                    call_id="c1",
                    tool_name="search_api_symbols",
                    arguments={"query": "furi_timer_alloc"},
                )
            )
            assert receipt.permission_status == PermissionStatus.BLOCKED_UNKNOWN_TOOL
            assert receipt.side_effects_occurred is False
            assert receipt.tool_result.is_error is True
        finally:
            ex_a.close()


@pytest.mark.corpus
@pytest.mark.ufbt
def test_held_out_tasks_pass_feasibility_and_ab_scorecard_is_valid() -> None:
    """Verify all 5 held-out reference solutions compile under ufbt and the A/B scorecard is complete."""
    feasibility = verify_held_out_task_feasibility()
    assert feasibility["all_reference_solutions_verified"] is True
    for td in HELD_OUT_TASKS:
        t_rep = feasibility["tasks"][td.spec.task_id]
        assert t_rep["passed_feasibility_gate"] is True
        assert len(t_rep["reference_fap_artifacts"]) == 1

    if not DEFAULT_M4_SCORECARD_PATH.is_file():
        pytest.skip("milestone4_ab_scorecard.json not generated yet")

    scorecard = json.loads(DEFAULT_M4_SCORECARD_PATH.read_text(encoding="utf-8"))
    assert scorecard["benchmark_version"] == HELD_OUT_BENCHMARK_VERSION
    assert scorecard["firmware_pin"]["momentum_commit"] == "d3f89dfe2ef6b01839201598e9be1590cba80322"
    assert scorecard["firmware_pin"]["sdk_api_version"] == "87.1"

    ca = scorecard["config_a_no_rag"]
    cb = scorecard["config_b_with_rag"]
    assert ca["enable_rag"] is False
    assert cb["enable_rag"] is True
    assert ca["task_count"] == 5
    assert cb["task_count"] == 5
    assert ca["total_rag_queries_issued"] == 0
    assert len(ca["per_task"]) == 5
    assert len(cb["per_task"]) == 5

    for rec in ca["per_task"] + cb["per_task"]:
        assert Path(rec["trace_jsonl_path"]).is_file()
        assert Path(rec["trace_summary_path"]).is_file()
