"""Step 5 of Milestone 3: End-to-End Coding Task Suite & Cross-Provider Verification Runner.

Per Architectural Revision 5, this benchmark is strictly separated from Milestone 2's retrieval
benchmark (`src/flipperdev/rag/benchmark.py`) and does NOT reuse `example_view_dispatcher`.

Defines two novel end-to-end Flipper Zero engineering tasks:
1. ``m3_synthesis_periodic_tick_counter`` (New Application Synthesis):
   Synthesize a complete external `.fap` (`application.fam` + `periodic_tick_counter.c`) combining
   `FuriTimer`, `FuriMessageQueue`, `ViewPort`, and `RECORD_GUI` with clean teardown.
2. ``m3_repair_broken_stopwatch_app`` (Broken Application Repair):
   Diagnose and repair a broken Flipper `.fap` containing a wrong-arity `furi_timer_alloc` call,
   a blocking `furi_delay_ms` inside a `Canvas*` draw callback (`FZ_RES_003`), and missing
   `gui_remove_view_port` / `furi_record_close(RECORD_GUI)` cleanup (`FZ_RES_001`).

Also verifies Acceptance Criterion 1: the exact same :class:`CodingTaskSpec` and
:class:`FlipperCodingAgent` execution loop runs against both :class:`DeterministicReplayAdapter`
and a real model provider (:class:`OllamaNativeAdapter`).
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from flipperdev.config import PROJECT_ROOT
from flipperdev.harness.agent_loop import (
    AgentBudgetConfig,
    AgentRunResult,
    CodingTaskSpec,
    FlipperCodingAgent,
)
from flipperdev.harness.model_contract import (
    DeterministicReplayAdapter,
    ModelTurnResponse,
    NormalizedToolCall,
    OllamaNativeAdapter,
    TerminationReason,
    TokenUsage,
)

DEFAULT_M3_RESULTS_PATH = PROJECT_ROOT / "data" / "rag" / "milestone3_harness_results.json"

# ---------------------------------------------------------------------------
# Novel Task 1: New Application Synthesis (`periodic_tick_counter`)
# ---------------------------------------------------------------------------

SYNTHESIS_TASK = CodingTaskSpec(
    task_id="m3_synthesis_periodic_tick_counter",
    title="Synthesize Periodic Tick Counter External FAP (FuriTimer + ViewPort + FuriMessageQueue)",
    task_kind="synthesis",
    user_prompt=(
        "Create a complete external Flipper Zero application in the workspace with two files:\n"
        "1. `application.fam` with `appid=\"periodic_tick_counter\"`, `apptype=FlipperAppType.EXTERNAL`, "
        "`entry_point=\"periodic_tick_counter_app\"`, `stack_size=1024`, `fap_category=\"Tools\"`, and `requires=[\"gui\"]`.\n"
        "2. `periodic_tick_counter.c` implementing `int32_t periodic_tick_counter_app(void* p)` that:\n"
        "   - Uses `FuriMessageQueue` (`furi_message_queue_alloc` / `furi_message_queue_free`) to receive input and timer events.\n"
        "   - Uses `FuriTimer` (`furi_timer_alloc`, `furi_timer_start`, `furi_timer_stop`, `furi_timer_free`) to increment a tick counter.\n"
        "   - Uses `ViewPort` (`view_port_alloc`, `view_port_draw_callback_set`, `view_port_input_callback_set`, `view_port_free`) "
        "and `Gui` (`furi_record_open(RECORD_GUI)`, `gui_add_view_port`, `gui_remove_view_port`, `furi_record_close(RECORD_GUI)`).\n"
        "   - Exits cleanly when `InputKeyBack` is pressed and releases all allocated resources.\n"
        "First search the SDK for `furi_timer_alloc` to confirm its exact parameter signature, write the files, "
        "and run `compile_with_ufbt` to verify a `.fap` binary is produced with zero errors."
    ),
    initial_files={},
    required_files=["application.fam", "periodic_tick_counter.c"],
    required_c_symbols=[
        "periodic_tick_counter_app",
        "furi_timer_alloc",
        "furi_timer_free",
        "furi_message_queue_alloc",
        "furi_message_queue_free",
        "view_port_alloc",
        "view_port_free",
        "gui_add_view_port",
        "gui_remove_view_port",
        "furi_record_open",
        "furi_record_close",
    ],
    require_clean_resource_diagnostics=True,
)


SYNTHESIS_FAM_CONTENT = """App(
    appid="periodic_tick_counter",
    name="Periodic Tick Counter",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="periodic_tick_counter_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui"],
)
"""

SYNTHESIS_C_CONTENT = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <stdio.h>

typedef enum {
    EventTypeTick,
    EventTypeKey,
} EventType;

typedef struct {
    EventType type;
    InputEvent input;
} TickAppEvent;

typedef struct {
    uint32_t ticks;
    FuriMessageQueue* queue;
} TickAppState;

static void tick_draw_callback(Canvas* canvas, void* ctx) {
    TickAppState* state = (TickAppState*)ctx;
    char buf[32];
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 4, 16, "Periodic Tick Counter");
    canvas_set_font(canvas, FontSecondary);
    snprintf(buf, sizeof(buf), "Ticks: %lu", (unsigned long)state->ticks);
    canvas_draw_str(canvas, 4, 34, buf);
    canvas_draw_str(canvas, 4, 52, "Press Back to exit");
}

static void tick_input_callback(InputEvent* input_event, void* ctx) {
    TickAppState* state = (TickAppState*)ctx;
    TickAppEvent ev = {.type = EventTypeKey, .input = *input_event};
    furi_message_queue_put(state->queue, &ev, 0);
}

static void tick_timer_callback(void* ctx) {
    TickAppState* state = (TickAppState*)ctx;
    TickAppEvent ev = {.type = EventTypeTick};
    furi_message_queue_put(state->queue, &ev, 0);
}

int32_t periodic_tick_counter_app(void* p) {
    UNUSED(p);
    TickAppState state = {.ticks = 0, .queue = NULL};
    state.queue = furi_message_queue_alloc(8, sizeof(TickAppEvent));

    ViewPort* view_port = view_port_alloc();
    view_port_draw_callback_set(view_port, tick_draw_callback, &state);
    view_port_input_callback_set(view_port, tick_input_callback, &state);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, view_port, GuiLayerFullscreen);

    FuriTimer* timer = furi_timer_alloc(tick_timer_callback, FuriTimerTypePeriodic, &state);
    furi_timer_start(timer, furi_ms_to_ticks(500));

    TickAppEvent ev;
    bool running = true;
    while(running) {
        if(furi_message_queue_get(state.queue, &ev, FuriWaitForever) == FuriStatusOk) {
            if(ev.type == EventTypeTick) {
                state.ticks++;
                view_port_update(view_port);
            } else if(ev.type == EventTypeKey) {
                if(ev.input.type == InputTypeShort && ev.input.key == InputKeyBack) {
                    running = false;
                }
            }
        }
    }

    furi_timer_stop(timer);
    furi_timer_free(timer);
    gui_remove_view_port(gui, view_port);
    view_port_free(view_port);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(state.queue);
    return 0;
}
"""


# ---------------------------------------------------------------------------
# Novel Task 2: Broken Application Repair (`broken_stopwatch_app`)
# ---------------------------------------------------------------------------

BROKEN_STOPWATCH_FAM = """App(
    appid="broken_stopwatch_app",
    name="Broken Stopwatch Repair",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="broken_stopwatch_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui"],
)
"""

BROKEN_STOPWATCH_INITIAL_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>

typedef struct {
    uint32_t elapsed_sec;
    FuriMessageQueue* queue;
} StopwatchState;

static void stopwatch_draw_cb(Canvas* canvas, void* ctx) {
    UNUSED(ctx);
    canvas_clear(canvas);
    // BUG 1 (FZ_RES_003): Blocking delay inside GUI draw callback
    furi_delay_ms(50);
    canvas_draw_str(canvas, 8, 24, "Stopwatch Running");
}

static void stopwatch_input_cb(InputEvent* ev, void* ctx) {
    StopwatchState* st = (StopwatchState*)ctx;
    furi_message_queue_put(st->queue, ev, 0);
}

static void stopwatch_timer_cb(void* ctx) {
    StopwatchState* st = (StopwatchState*)ctx;
    st->elapsed_sec++;
}

int32_t broken_stopwatch_app(void* p) {
    UNUSED(p);
    StopwatchState st = {.elapsed_sec = 0, .queue = NULL};
    st.queue = furi_message_queue_alloc(8, sizeof(InputEvent));

    ViewPort* vp = view_port_alloc();
    view_port_draw_callback_set(vp, stopwatch_draw_cb, &st);
    view_port_input_callback_set(vp, stopwatch_input_cb, &st);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, vp, GuiLayerFullscreen);

    // BUG 2 (Compiler Error): Missing FuriTimerTypePeriodic argument to furi_timer_alloc
    FuriTimer* timer = furi_timer_alloc(stopwatch_timer_cb, &st);
    furi_timer_start(timer, furi_ms_to_ticks(1000));

    InputEvent ev;
    while(furi_message_queue_get(st.queue, &ev, FuriWaitForever) == FuriStatusOk) {
        if(ev.type == InputTypeShort && ev.key == InputKeyBack) {
            break;
        }
    }

    furi_timer_stop(timer);
    furi_timer_free(timer);
    view_port_free(vp);
    furi_message_queue_free(st.queue);
    // BUG 3 (FZ_RES_001): Missing gui_remove_view_port(gui, vp) and furi_record_close(RECORD_GUI)
    return 0;
}
"""

REPAIRED_STOPWATCH_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>

typedef struct {
    uint32_t elapsed_sec;
    FuriMessageQueue* queue;
} StopwatchState;

static void stopwatch_draw_cb(Canvas* canvas, void* ctx) {
    UNUSED(ctx);
    canvas_clear(canvas);
    canvas_draw_str(canvas, 8, 24, "Stopwatch Running");
}

static void stopwatch_input_cb(InputEvent* ev, void* ctx) {
    StopwatchState* st = (StopwatchState*)ctx;
    furi_message_queue_put(st->queue, ev, 0);
}

static void stopwatch_timer_cb(void* ctx) {
    StopwatchState* st = (StopwatchState*)ctx;
    st->elapsed_sec++;
}

int32_t broken_stopwatch_app(void* p) {
    UNUSED(p);
    StopwatchState st = {.elapsed_sec = 0, .queue = NULL};
    st.queue = furi_message_queue_alloc(8, sizeof(InputEvent));

    ViewPort* vp = view_port_alloc();
    view_port_draw_callback_set(vp, stopwatch_draw_cb, &st);
    view_port_input_callback_set(vp, stopwatch_input_cb, &st);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, vp, GuiLayerFullscreen);

    FuriTimer* timer = furi_timer_alloc(stopwatch_timer_cb, FuriTimerTypePeriodic, &st);
    furi_timer_start(timer, furi_ms_to_ticks(1000));

    InputEvent ev;
    while(furi_message_queue_get(st.queue, &ev, FuriWaitForever) == FuriStatusOk) {
        if(ev.type == InputTypeShort && ev.key == InputKeyBack) {
            break;
        }
    }

    furi_timer_stop(timer);
    furi_timer_free(timer);
    gui_remove_view_port(gui, vp);
    view_port_free(vp);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(st.queue);
    return 0;
}
"""

REPAIR_TASK = CodingTaskSpec(
    task_id="m3_repair_broken_stopwatch_app",
    title="Repair Broken Stopwatch App (Compiler Error + Draw Delay Hazard + GUI Leak)",
    task_kind="repair",
    user_prompt=(
        "The workspace contains a broken Flipper Zero application (`application.fam` and `broken_stopwatch.c`).\n"
        "1. Read `broken_stopwatch.c` and run `compile_with_ufbt` to inspect both the compiler errors and "
        "resource-lifecycle diagnostic findings.\n"
        "2. Search the SDK for `furi_timer_alloc` if needed.\n"
        "3. Fix all compiler errors and all resource-lifecycle diagnostic errors in `broken_stopwatch.c`:\n"
        "   - Fix the `furi_timer_alloc` call to pass `FuriTimerTypePeriodic` as the second argument.\n"
        "   - Remove `furi_delay_ms(50)` from `stopwatch_draw_cb`.\n"
        "   - Add `gui_remove_view_port(gui, vp);` and `furi_record_close(RECORD_GUI);` during teardown.\n"
        "4. Run `compile_with_ufbt` to verify that a `.fap` binary is built with zero errors and zero resource findings."
    ),
    initial_files={
        "application.fam": BROKEN_STOPWATCH_FAM,
        "broken_stopwatch.c": BROKEN_STOPWATCH_INITIAL_C,
    },
    required_files=["application.fam", "broken_stopwatch.c"],
    required_c_symbols=[
        "broken_stopwatch_app",
        "FuriTimerTypePeriodic",
        "gui_remove_view_port",
        "furi_record_close",
    ],
    require_clean_resource_diagnostics=True,
)


def build_synthesis_replay_adapter() -> DeterministicReplayAdapter:
    """Scripted turns for `m3_synthesis_periodic_tick_counter` exercising RAG, write, compile, and verification."""
    turns = [
        ModelTurnResponse(
            provider_name="replay",
            model_id="deterministic-replay-v1",
            assistant_text="I will first query the Momentum SDK knowledge base for `furi_timer_alloc` to confirm its signature.",
            tool_calls=[
                NormalizedToolCall(
                    call_id="call_syn_1",
                    tool_name="search_api_symbols",
                    arguments={"query": "furi_timer_alloc", "top_k": 3, "require_exported": True},
                )
            ],
            termination_reason=TerminationReason.TOOL_CALL,
            usage=TokenUsage(prompt_tokens=310, completion_tokens=45),
            latency_ms=1.2,
        ),
        ModelTurnResponse(
            provider_name="replay",
            model_id="deterministic-replay-v1",
            assistant_text="Now I will write `application.fam` and `periodic_tick_counter.c` and compile with `ufbt`.",
            tool_calls=[
                NormalizedToolCall(
                    call_id="call_syn_2",
                    tool_name="write_file",
                    arguments={
                        "rel_path": "application.fam",
                        "content": SYNTHESIS_FAM_CONTENT,
                        "overwrite": True,
                    },
                ),
                NormalizedToolCall(
                    call_id="call_syn_3",
                    tool_name="write_file",
                    arguments={
                        "rel_path": "periodic_tick_counter.c",
                        "content": SYNTHESIS_C_CONTENT,
                        "overwrite": True,
                    },
                ),
                NormalizedToolCall(
                    call_id="call_syn_4",
                    tool_name="compile_with_ufbt",
                    arguments={"clean": False},
                ),
            ],
            termination_reason=TerminationReason.TOOL_CALL,
            usage=TokenUsage(prompt_tokens=640, completion_tokens=390),
            latency_ms=2.4,
        ),
        ModelTurnResponse(
            provider_name="replay",
            model_id="deterministic-replay-v1",
            assistant_text="The application compiled cleanly into `periodic_tick_counter.fap` with zero compiler errors and zero resource-lifecycle findings.",
            tool_calls=[],
            termination_reason=TerminationReason.COMPLETE,
            usage=TokenUsage(prompt_tokens=820, completion_tokens=35),
            latency_ms=0.8,
        ),
    ]
    return DeterministicReplayAdapter(turns)


def build_repair_replay_adapter() -> DeterministicReplayAdapter:
    """Scripted turns for `m3_repair_broken_stopwatch_app` exercising read, failed compile + diagnostics, repair, and recompile."""
    turns = [
        ModelTurnResponse(
            provider_name="replay",
            model_id="deterministic-replay-v1",
            assistant_text="I will inspect `broken_stopwatch.c` and run `compile_with_ufbt` to observe the compiler and resource diagnostics.",
            tool_calls=[
                NormalizedToolCall(
                    call_id="call_rep_1",
                    tool_name="read_file",
                    arguments={"rel_path": "broken_stopwatch.c"},
                ),
                NormalizedToolCall(
                    call_id="call_rep_2",
                    tool_name="compile_with_ufbt",
                    arguments={"clean": False},
                ),
            ],
            termination_reason=TerminationReason.TOOL_CALL,
            usage=TokenUsage(prompt_tokens=350, completion_tokens=52),
            latency_ms=1.1,
        ),
        ModelTurnResponse(
            provider_name="replay",
            model_id="deterministic-replay-v1",
            assistant_text="I see the compiler error on `furi_timer_alloc` and the `FZ_RES_001` / `FZ_RES_003` resource findings. Let's verify `furi_timer_alloc` in the SDK and write the repaired file.",
            tool_calls=[
                NormalizedToolCall(
                    call_id="call_rep_3",
                    tool_name="search_api_symbols",
                    arguments={"query": "furi_timer_alloc", "top_k": 2, "require_exported": True},
                ),
                NormalizedToolCall(
                    call_id="call_rep_4",
                    tool_name="write_file",
                    arguments={
                        "rel_path": "broken_stopwatch.c",
                        "content": REPAIRED_STOPWATCH_C,
                        "overwrite": True,
                    },
                ),
                NormalizedToolCall(
                    call_id="call_rep_5",
                    tool_name="compile_with_ufbt",
                    arguments={"clean": False},
                ),
            ],
            termination_reason=TerminationReason.TOOL_CALL,
            usage=TokenUsage(prompt_tokens=910, completion_tokens=340),
            latency_ms=1.9,
        ),
        ModelTurnResponse(
            provider_name="replay",
            model_id="deterministic-replay-v1",
            assistant_text="Both the `ufbt` build and the resource-lifecycle diagnostic analyzer now pass with zero errors.",
            tool_calls=[],
            termination_reason=TerminationReason.COMPLETE,
            usage=TokenUsage(prompt_tokens=1150, completion_tokens=28),
            latency_ms=0.7,
        ),
    ]
    return DeterministicReplayAdapter(turns)


def run_milestone3_evaluation(
    ollama_model: str = "qwen3.5:4b-mlx",
    output_path: Path = DEFAULT_M3_RESULTS_PATH,
) -> dict[str, Any]:
    """Run the Milestone 3 end-to-end coding suite across Replay and Live Ollama adapters."""
    results: dict[str, Any] = {
        "replay_runs": {},
        "live_provider_runs": {},
    }

    # 1. Deterministic Replay Runs on Both Novel Tasks (Synthesis + Repair)
    for task, adapter_factory in (
        (SYNTHESIS_TASK, build_synthesis_replay_adapter),
        (REPAIR_TASK, build_repair_replay_adapter),
    ):
        with tempfile.TemporaryDirectory(prefix=f"flipperdev_m3_replay_{task.task_id}_") as tmp:
            agent = FlipperCodingAgent(adapter=adapter_factory(), budget=AgentBudgetConfig())
            res: AgentRunResult = agent.run_task(task, Path(tmp))
            results["replay_runs"][task.task_id] = res.model_dump()

    # 2. Live Provider Run (Same Repair Task & Unchanged Agent Loop on Local Ollama Model)
    with tempfile.TemporaryDirectory(prefix="flipperdev_m3_ollama_repair_") as tmp:
        ollama_adapter = OllamaNativeAdapter(model_name=ollama_model, timeout_sec=180.0, think=False)
        live_agent = FlipperCodingAgent(
            adapter=ollama_adapter,
            budget=AgentBudgetConfig(max_iterations=8, max_tool_calls=16, max_repair_iterations=4),
        )
        live_res = live_agent.run_task(REPAIR_TASK, Path(tmp))
        results["live_provider_runs"][f"ollama:{ollama_model}:{REPAIR_TASK.task_id}"] = live_res.model_dump()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run Milestone 3 coding agent benchmark across Replay and Ollama providers.")
    ap.add_argument("--ollama-model", type=str, default="qwen3.5:4b-mlx")
    ap.add_argument("--output", type=Path, default=DEFAULT_M3_RESULTS_PATH)
    args = ap.parse_args(argv)

    res = run_milestone3_evaluation(ollama_model=args.ollama_model, output_path=args.output)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
