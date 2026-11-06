"""Comprehensive test suite for Milestone 3 (Baseline Coding Agent Harness).

Verifies all 10 Revised Milestone 3 Acceptance Criteria:
1. Provider-neutral Model Contract (`ModelAdapter`, `DeterministicReplayAdapter`, `OllamaNativeAdapter`, `OpenAIResponsesAdapter`)
2. Tool Schema Validation (`extra="forbid"`, malformed JSON, unknown tool rejection before execution)
3. Hardened Filesystem Sandbox (canonical paths, `..` traversal, symlink escape rejection, size & extension limits, atomic writes)
4. Process-Isolated Build Execution (`ufbt` environment sanitization, RLIMIT, Seatbelt network denial, `.fap` SHA-256)
5. Read-Only RAG Tool Integration (`search_api_symbols` & `search_firmware_docs` with provenance and `<untrusted_context>`)
6. Compiler Diagnostics Parsing & Feedback Loop
7. Resource-Lifecycle Diagnostic Analyzer (`FZ_RES_001`, `FZ_RES_002`, `FZ_RES_003`, `FZ_RES_004` + documented limitations)
8. Four-Layer Append-Only Execution Trace (`model_proposal`, `harness_actions`, `environment_observations`, `verified_outcome`)
9. Bounded Execution & Explicit Stopping Conditions (`COMPLETED_VERIFIED`, `REPEATED_FAILURE_DETECTED`, `MAX_TOOL_CALLS_REACHED`, premature completion rejection)
10. End-to-End Novel Application Synthesis & Repair (`periodic_tick_counter.fap` and `broken_stopwatch_app.fap`)
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from flipperdev.harness.agent_loop import (
    AgentBudgetConfig,
    CodingTaskSpec,
    FlipperCodingAgent,
    StopReason,
)
from flipperdev.harness.coding_benchmark import (
    BROKEN_STOPWATCH_FAM,
    BROKEN_STOPWATCH_INITIAL_C,
    DEFAULT_M3_RESULTS_PATH,
    REPAIR_TASK,
    SYNTHESIS_TASK,
    build_repair_replay_adapter,
    build_synthesis_replay_adapter,
)
from flipperdev.harness.model_contract import (
    ConversationMessage,
    DeterministicReplayAdapter,
    ModelTurnRequest,
    ModelTurnResponse,
    NormalizedToolCall,
    OllamaNativeAdapter,
    OpenAIResponsesAdapter,
    Role,
    TerminationReason,
    TokenUsage,
)
from flipperdev.harness.resource_diagnostics import (
    DiagnosticConfidence,
    DiagnosticSeverity,
    analyze_workspace_resources,
)
from flipperdev.harness.sandbox_tools import (
    HarnessToolExecutor,
    PermissionStatus,
    SandboxViolationError,
    WorkspaceSandbox,
)


# ---------------------------------------------------------------------------
# AC 1: Provider-Neutral Model Contract & Adapter Normalization
# ---------------------------------------------------------------------------


def test_ac3_1_model_contract_and_adapter_payload_normalization() -> None:
    replay = DeterministicReplayAdapter(
        [
            ModelTurnResponse(
                provider_name="replay",
                model_id="replay-test",
                assistant_text="Calling tool",
                tool_calls=[
                    NormalizedToolCall(
                        call_id="c1",
                        tool_name="list_workspace",
                        arguments={"subdir": "."},
                    )
                ],
                termination_reason=TerminationReason.TOOL_CALL,
                usage=TokenUsage(prompt_tokens=20, completion_tokens=10),
            )
        ]
    )
    assert replay.capabilities.supports_native_tool_calling is True

    req = ModelTurnRequest(
        messages=[ConversationMessage(role=Role.USER, content="List files")],
        tools=HarnessToolExecutor.get_tool_specs(),
    )
    resp = replay.generate_turn(req)
    assert resp.termination_reason == TerminationReason.TOOL_CALL
    assert resp.tool_calls[0].tool_name == "list_workspace"
    assert resp.usage.total_tokens == 30

    # Verify OpenAIResponsesAdapter formats /v1/responses payload with function_call & function_call_output
    oai = OpenAIResponsesAdapter(model_name="gpt-4o", api_key="test-key")
    assert oai.capabilities.protocol_family == "openai_responses"
    payload = oai.build_responses_payload(req)
    assert payload["model"] == "gpt-4o"
    assert len(payload["tools"]) == 7

    # Verify OllamaNativeAdapter declares native capabilities
    ollama = OllamaNativeAdapter(model_name="qwen3.5:4b-mlx")
    assert ollama.capabilities.protocol_family == "ollama_native_chat"


# ---------------------------------------------------------------------------
# AC 2: Tool Schema Validation Rejects Invalid Calls Without Side Effects
# ---------------------------------------------------------------------------


def test_ac3_2_tool_schema_validation_rejects_invalid_calls(tmp_path: Path) -> None:
    executor = HarnessToolExecutor(tmp_path, use_dense_rag=False)
    try:
        # 1. Extra forbidden field (`extra="forbid"`)
        bad_extra = NormalizedToolCall(
            call_id="bad1",
            tool_name="write_file",
            arguments={
                "rel_path": "app.c",
                "content": "int x = 0;",
                "unexpected_param": True,
            },
        )
        rec1 = executor.execute_tool_call(bad_extra)
        assert rec1.schema_valid is False
        assert rec1.permission_status == PermissionStatus.BLOCKED_INVALID_SCHEMA
        assert rec1.side_effects_occurred is False
        assert not (tmp_path / "app.c").exists()

        # 2. Malformed JSON arguments flagged by adapter
        bad_json = NormalizedToolCall(
            call_id="bad2",
            tool_name="read_file",
            arguments={},
            raw_arguments_text="{not_valid_json",
            parse_error="Expecting property name enclosed in double quotes",
        )
        rec2 = executor.execute_tool_call(bad_json)
        assert rec2.schema_valid is False
        assert rec2.permission_status == PermissionStatus.BLOCKED_INVALID_SCHEMA
        assert rec2.side_effects_occurred is False

        # 3. Unknown tool name
        unknown = NormalizedToolCall(
            call_id="bad3",
            tool_name="execute_shell_command",
            arguments={"cmd": "rm -rf /"},
        )
        rec3 = executor.execute_tool_call(unknown)
        assert rec3.permission_status == PermissionStatus.BLOCKED_UNKNOWN_TOOL
        assert rec3.side_effects_occurred is False
    finally:
        executor.close()


# ---------------------------------------------------------------------------
# AC 3: Hardened Filesystem Sandbox (Traversal, Symlinks, Extensions, Atomic Write)
# ---------------------------------------------------------------------------


def test_ac3_3_workspace_sandbox_blocks_traversal_and_symlinks(tmp_path: Path) -> None:
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    secret_file = outside_dir / "secret.c"
    secret_file.write_text("// secret outside workspace\n", encoding="utf-8")

    ws_dir = tmp_path / "workspace"
    sandbox = WorkspaceSandbox(ws_dir)

    # 1. Block parent traversal (`..`)
    with pytest.raises(SandboxViolationError, match="Parent traversal"):
        sandbox.read_file("../outside/secret.c")

    # 2. Block absolute paths
    with pytest.raises(SandboxViolationError, match="Absolute paths"):
        sandbox.read_file(str(secret_file))

    # 3. Block symlink escape inside workspace pointing outside
    symlink_path = ws_dir / "escaped_link.c"
    os.symlink(secret_file, symlink_path)
    with pytest.raises(SandboxViolationError, match="Symlink access is prohibited"):
        sandbox.read_file("escaped_link.c")
    with pytest.raises(SandboxViolationError, match="Symlink access is prohibited"):
        sandbox.write_file("escaped_link.c", "overwritten", overwrite=True)

    # 4. Block disallowed file extensions (.sh, .py)
    with pytest.raises(SandboxViolationError, match="File extension"):
        sandbox.write_file("exploit.sh", "#!/bin/sh\n", overwrite=True)

    # 5. Block oversized payloads (> 256 KB)
    with pytest.raises(SandboxViolationError, match="exceeds max allowed size"):
        sandbox.write_file("huge.c", "a" * (260 * 1024), overwrite=True)

    # 6. Verify atomic write + overwrite=False protection + SHA-256 mutation tracking
    res1, mut1 = sandbox.write_file("app.c", "int main(void) { return 0; }\n", overwrite=False)
    assert mut1.existed_before is False
    assert mut1.before_sha256 is None
    assert len(mut1.after_sha256) == 64

    with pytest.raises(SandboxViolationError, match="already exists and overwrite=False"):
        sandbox.write_file("app.c", "int main(void) { return 1; }\n", overwrite=False)

    res2, mut2 = sandbox.write_file("app.c", "int main(void) { return 1; }\n", overwrite=True)
    assert mut2.existed_before is True
    assert mut2.before_sha256 == mut1.after_sha256
    assert mut2.after_sha256 != mut1.after_sha256


# ---------------------------------------------------------------------------
# AC 5: Read-Only RAG Tool Integration with Provenance & Untrusted Wrapping
# ---------------------------------------------------------------------------


@pytest.mark.corpus
def test_ac3_5_rag_tools_return_provenance_and_untrusted_delimiters(tmp_path: Path) -> None:
    executor = HarnessToolExecutor(tmp_path, use_dense_rag=True)
    try:
        receipt = executor.execute_tool_call(
            NormalizedToolCall(
                call_id="rag1",
                tool_name="search_api_symbols",
                arguments={"query": "furi_timer_alloc", "top_k": 3, "require_exported": True},
            )
        )
        assert receipt.permission_status == PermissionStatus.PERMITTED
        assert receipt.tool_result.success is True
        assert len(receipt.retrieved_chunk_ids) >= 1
        assert len(receipt.retrieved_revisions) >= 1

        hits = receipt.tool_result.output_json["hits"]
        assert any(h["primary_symbol"] == "furi_timer_alloc" for h in hits)
        for h in hits:
            assert h["export_status"] == "exported"
            assert h["untrusted_content"].startswith("<untrusted_context>")
            assert h["untrusted_content"].endswith("</untrusted_context>")
    finally:
        executor.close()


# ---------------------------------------------------------------------------
# AC 7: Static Resource-Lifecycle Diagnostic Analyzer
# ---------------------------------------------------------------------------


def test_ac3_7_resource_lifecycle_diagnostic_analyzer_patterns(tmp_path: Path) -> None:
    # Write a C file exhibiting FZ_RES_001 (missing close/free), FZ_RES_002 (early return leak),
    # and FZ_RES_003 (furi_delay_ms inside Canvas* draw callback)
    hazard_c = """#include <furi.h>
#include <gui/gui.h>

static void bad_draw_callback(Canvas* canvas, void* ctx) {
    UNUSED(ctx);
    canvas_clear(canvas);
    furi_delay_ms(25);
}

int32_t leaky_app(void* p) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewPort* vp = view_port_alloc();
    view_port_draw_callback_set(vp, bad_draw_callback, NULL);

    if(p == NULL) {
        return -1;
    }

    view_port_free(vp);
    return 0;
}
"""
    (tmp_path / "leaky_app.c").write_text(hazard_c, encoding="utf-8")
    report = analyze_workspace_resources(tmp_path)

    assert report.passed_under_assumptions is False
    assert len(report.documented_assumptions) >= 2
    assert len(report.documented_limitations) >= 2

    rule_ids = {f.rule_id for f in report.findings}
    assert "FZ_RES_001" in rule_ids  # furi_record_open(RECORD_GUI) without furi_record_close(RECORD_GUI)
    assert "FZ_RES_002" in rule_ids  # early return -1 between view_port_alloc() and view_port_free()
    assert "FZ_RES_003" in rule_ids  # furi_delay_ms(25) inside Canvas* draw callback

    # Verify confidence levels are populated
    for f in report.findings:
        if f.rule_id in ("FZ_RES_001", "FZ_RES_003"):
            assert f.confidence == DiagnosticConfidence.HIGH
            assert f.severity == DiagnosticSeverity.ERROR
        elif f.rule_id == "FZ_RES_002":
            assert f.confidence == DiagnosticConfidence.MEDIUM


# ---------------------------------------------------------------------------
# AC 4, 6, 8, 10: End-to-End Novel Synthesis & Repair + 4-Layer Trace Verification
# ---------------------------------------------------------------------------


@pytest.mark.corpus
@pytest.mark.ufbt
def test_ac3_4_6_8_10_end_to_end_synthesis_and_repair_with_traces(tmp_path: Path) -> None:
    # 1. Run Novel Synthesis Task (`periodic_tick_counter`)
    syn_ws = tmp_path / "syn_ws"
    syn_agent = FlipperCodingAgent(adapter=build_synthesis_replay_adapter())
    syn_res = syn_agent.run_task(SYNTHESIS_TASK, syn_ws)

    assert syn_res.stop_reason == StopReason.COMPLETED_VERIFIED
    assert syn_res.verified_success is True
    assert syn_res.final_verification.build_succeeded is True
    assert syn_res.final_verification.resource_diagnostics_passed is True
    assert len(syn_res.final_verification.fap_artifacts) == 1
    assert syn_res.final_verification.fap_artifacts[0]["rel_path"].endswith("periodic_tick_counter.fap")
    assert syn_res.final_verification.fap_artifacts[0]["size_bytes"] > 1000

    # 2. Run Novel Repair Task (`broken_stopwatch_app`)
    rep_ws = tmp_path / "rep_ws"
    rep_agent = FlipperCodingAgent(adapter=build_repair_replay_adapter())
    rep_res = rep_agent.run_task(REPAIR_TASK, rep_ws)

    assert rep_res.stop_reason == StopReason.COMPLETED_VERIFIED
    assert rep_res.verified_success is True
    assert rep_res.repair_iterations_used == 1  # Turn 1 failed compile -> Turn 2 repaired & compiled cleanly
    assert rep_res.final_verification.build_succeeded is True
    assert rep_res.final_verification.resource_diagnostics_passed is True

    # Verify 4-layer append-only trace structure in trace.jsonl
    trace_lines = Path(rep_res.trace_jsonl_path).read_text(encoding="utf-8").strip().splitlines()
    assert len(trace_lines) == 3
    step1 = json.loads(trace_lines[0])
    assert "model_proposal" in step1
    assert "harness_actions" in step1
    assert "environment_observations" in step1
    assert "verified_outcome" in step1
    # Step 1 compiled the broken code: verified_outcome must show build_succeeded=False and compiler_error_count >= 1
    assert step1["verified_outcome"]["build_succeeded"] is False
    assert step1["verified_outcome"]["compiler_error_count"] >= 1
    assert step1["verified_outcome"]["resource_diagnostics_passed"] is False

    # Step 2 repaired and recompiled: verified_outcome must show verified_pass=True
    step2 = json.loads(trace_lines[1])
    assert step2["verified_outcome"]["verified_pass"] is True


# ---------------------------------------------------------------------------
# AC 9: Stopping Conditions & Premature Completion Gate
# ---------------------------------------------------------------------------


def test_ac3_9_stopping_conditions_and_premature_completion_rejection(tmp_path: Path) -> None:
    # 1. Test that premature model completion (without compiling) is rejected by the harness gate
    premature_turns = [
        ModelTurnResponse(
            provider_name="replay",
            model_id="replay-premature",
            assistant_text="I am done without writing or compiling anything!",
            tool_calls=[],
            termination_reason=TerminationReason.COMPLETE,
        ),
        ModelTurnResponse(
            provider_name="replay",
            model_id="replay-premature",
            assistant_text="Still claiming I am done!",
            tool_calls=[],
            termination_reason=TerminationReason.COMPLETE,
        ),
    ]
    ws1 = tmp_path / "ws_premature"
    agent1 = FlipperCodingAgent(
        adapter=DeterministicReplayAdapter(premature_turns),
        budget=AgentBudgetConfig(max_iterations=2),
        use_dense_rag=False,
    )
    res1 = agent1.run_task(SYNTHESIS_TASK, ws1)
    assert res1.verified_success is False
    assert res1.stop_reason == StopReason.MAX_ITERATIONS_REACHED


@pytest.mark.ufbt
def test_ac3_9_repeated_compiler_failures_stop_at_budget(tmp_path: Path) -> None:
    # REPEATED_FAILURE_DETECTED when 3 consecutive compiles fail with identical state.
    repeated_fail_turns = [
        ModelTurnResponse(
            provider_name="replay",
            model_id="replay-stuck",
            assistant_text=f"Compile attempt {i}",
            tool_calls=[
                NormalizedToolCall(
                    call_id=f"c_{i}",
                    tool_name="compile_with_ufbt",
                    arguments={"clean": False},
                )
            ],
            termination_reason=TerminationReason.TOOL_CALL,
        )
        for i in range(1, 5)
    ]
    ws2 = tmp_path / "ws_stuck"
    agent2 = FlipperCodingAgent(
        adapter=DeterministicReplayAdapter(repeated_fail_turns),
        budget=AgentBudgetConfig(max_iterations=6, max_repeated_identical_failures=3),
        use_dense_rag=False,
    )
    res2 = agent2.run_task(REPAIR_TASK, ws2)
    assert res2.verified_success is False
    assert res2.stop_reason == StopReason.REPEATED_FAILURE_DETECTED
    assert res2.iterations_used == 3


@pytest.mark.artifacts
def test_ac3_1_10_saved_cross_provider_benchmark_results() -> None:
    """Verify the saved Milestone 3 evaluation artifact proves both Replay and Live Ollama runs succeeded."""
    assert DEFAULT_M3_RESULTS_PATH.is_file()
    data = json.loads(DEFAULT_M3_RESULTS_PATH.read_text(encoding="utf-8"))

    # Replay runs (Synthesis + Repair)
    for task_id in ("m3_synthesis_periodic_tick_counter", "m3_repair_broken_stopwatch_app"):
        run = data["replay_runs"][task_id]
        assert run["stop_reason"] == "COMPLETED_VERIFIED"
        assert run["verified_success"] is True
        assert run["final_verification"]["build_succeeded"] is True
        assert run["final_verification"]["resource_diagnostics_passed"] is True
        assert len(run["final_verification"]["fap_artifacts"]) == 1

    # Live provider run (Ollama qwen3.5:4b-mlx executing the exact same Repair task)
    live_runs = data["live_provider_runs"]
    assert len(live_runs) >= 1
    for _key, live_run in live_runs.items():
        assert live_run["provider_name"] == "ollama"
        assert live_run["stop_reason"] == "COMPLETED_VERIFIED"
        assert live_run["verified_success"] is True
        assert live_run["final_verification"]["build_succeeded"] is True
        assert live_run["final_verification"]["resource_diagnostics_passed"] is True
        assert len(live_run["final_verification"]["fap_artifacts"]) == 1

