"""Milestone 4: Held-Out Base-Model Coding Benchmark (Configuration A vs. Configuration B).

Establishes a versioned, family-separated held-out coding benchmark (`m4_held_out_v1`) with:
1. **Frozen Task-Family Split (`HELD_OUT_TASK_FAMILIES`)**:
   Explicitly blocks entire held-out task families and seed paths from entering Milestone 5
   synthetic teacher packets or fine-tuning datasets.
2. **Independent Executable & Structural Verification**:
   - Isolated `ufbt` compilation against pinned Momentum Firmware (`d3f89dfe`, SDK API `87.1`).
   - AST-based verification of required C symbols and absence of forbidden C symbols (`tree-sitter-c`).
   - `application.fam` AST manifest validation (`parse_fam_file`).
   - Static resource-lifecycle diagnostics (`analyze_workspace_resources`).
   - SDK API compatibility & hallucination audit against `targets/f7/api_symbols.csv` (`v87.1`),
     counting private API calls (`ExportStatus.EXPLICITLY_PRIVATE`) and nonexistent/hallucinated
     Flipper SDK calls across all model-written C code in the trajectory.
3. **Controlled A/B Evaluation (`run_milestone4_ab_benchmark`)**:
   Runs the exact same unmodified base model, task prompts, iteration/token budgets, and firmware pin
   under **Configuration A (`enable_rag=False`, no RAG)** and **Configuration B (`enable_rag=True`,
   corrected Hybrid RAG)**, saving per-task traces and a reproducible A/B scorecard.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import tree_sitter_c as tsc
from pydantic import BaseModel, ConfigDict, Field
from tree_sitter import Language, Node, Parser

from flipperdev.config import PROJECT_ROOT, load_firmware_pin
from flipperdev.data_pipeline.fam_parser import parse_fam_source
from flipperdev.harness.agent_loop import (
    AgentBudgetConfig,
    AgentRunResult,
    CodingTaskSpec,
    FlipperCodingAgent,
    evaluate_workspace_verification,
)
from flipperdev.harness.model_contract import (
    DeterministicReplayAdapter,
    ModelAdapter,
    ModelTurnResponse,
    NormalizedToolCall,
    OllamaNativeAdapter,
    TerminationReason,
    TokenUsage,
)
from flipperdev.harness.resource_diagnostics import analyze_workspace_resources
from flipperdev.harness.sandbox_tools import HarnessToolExecutor, run_isolated_ufbt_build
from flipperdev.rag.lexical_index import DEFAULT_SQLITE_PATH
from flipperdev.rag.schemas import ExportStatus
from flipperdev.rag.structural_chunker import parse_api_symbols_csv

HELD_OUT_BENCHMARK_VERSION = "m4_held_out_v1"
DEFAULT_M4_DIR = PROJECT_ROOT / "data" / "evaluation"
DEFAULT_M4_TRACES_DIR = DEFAULT_M4_DIR / "m4_ab_traces"
DEFAULT_M4_SCORECARD_PATH = DEFAULT_M4_DIR / "milestone4_ab_scorecard.json"

_C_PARSER = Parser(Language(tsc.language()))

# ---------------------------------------------------------------------------
# Frozen Held-Out Task Family Split & Contamination Blocklist
# ---------------------------------------------------------------------------

HELD_OUT_TASK_FAMILIES: dict[str, dict[str, Any]] = {
    "eval_family_notification_vibro_led": {
        "description": "Notification service (RECORD_NOTIFICATION) vibro/LED sequence alerts triggered by GUI input.",
        "reserved_paths": [
            "applications/settings/notification_app",
            "applications/services/notification/notification_messages.h",
            "applications/services/notification/notification.h",
        ],
        "reserved_symbols": [
            "sequence_single_vibro",
            "notification_message_block",
        ],
    },
    "eval_family_storage_file_io": {
        "description": "Storage service (RECORD_STORAGE) file allocation, open/write/close lifecycle on SD card.",
        "reserved_paths": [
            "applications/examples/example_apps_data",
            "applications/examples/example_apps_assets",
        ],
        "reserved_symbols": [
            "FSOM_CREATE_ALWAYS",
            "FSAM_WRITE",
            "storage_file_write",
        ],
    },
    "eval_family_furi_stream_buffer": {
        "description": "FuriStreamBuffer RTOS byte stream allocation, send/receive, and teardown.",
        "reserved_paths": [
            "furi/core/stream_buffer.h",
            "furi/core/stream_buffer.c",
        ],
        "reserved_symbols": [
            "furi_stream_buffer_alloc",
            "furi_stream_buffer_send",
            "furi_stream_buffer_receive",
            "furi_stream_buffer_free",
        ],
    },
    "eval_family_gui_dialog_ex": {
        "description": "DialogEx GUI confirmation module with header/text/button callbacks attached to ViewDispatcher.",
        "reserved_paths": [
            "applications/services/gui/modules/dialog_ex.h",
            "applications/services/gui/modules/dialog_ex.c",
        ],
        "reserved_symbols": [
            "dialog_ex_alloc",
            "dialog_ex_set_header",
            "dialog_ex_set_left_button_text",
            "dialog_ex_set_right_button_text",
            "dialog_ex_free",
        ],
    },
    "eval_family_storage_dir_walk_repair": {
        "description": "Directory walk repair replacing private storage_dir_rewind with exported storage_dir_close + storage_dir_open and fixing early-return leaks.",
        "reserved_paths": [
            "applications/services/storage/filesystem_api_internal.h",
            "applications/main/archive/helpers/archive_files.c",
        ],
        "reserved_symbols": [
            "storage_dir_rewind",
            "storage_dir_open",
            "storage_dir_read",
            "storage_dir_close",
        ],
    },
    # Also block Milestone 1 smoke and Milestone 3 demonstration families from training data
    "m1_smoke_example_view_dispatcher": {
        "description": "Milestone 1 uFBT smoke test fixture (example_view_dispatcher).",
        "reserved_paths": [
            "applications/examples/example_view_dispatcher",
        ],
        "reserved_symbols": [
            "example_view_dispatcher_app",
        ],
    },
    "m3_demo_periodic_tick_and_stopwatch": {
        "description": "Milestone 3 harness demonstration tasks (periodic_tick_counter and broken_stopwatch_app).",
        "reserved_paths": [],
        "reserved_symbols": [
            "periodic_tick_counter_app",
            "broken_stopwatch_app",
        ],
    },
}


def check_candidate_against_held_out_families(
    task_family: str,
    source_paths: list[str],
    referenced_symbols: list[str] | None = None,
) -> tuple[bool, list[str]]:
    """Return `(is_clean, contamination_reasons)` checking a training candidate against held-out families."""
    reasons: list[str] = []
    if task_family in HELD_OUT_TASK_FAMILIES:
        reasons.append(f"EVAL_FAMILY_CONTAMINATION: task_family={task_family!r} is a reserved held-out family")

    for fam_id, meta in HELD_OUT_TASK_FAMILIES.items():
        for res_path in meta["reserved_paths"]:
            for sp in source_paths:
                if sp == res_path or sp.startswith(res_path.rstrip("/") + "/"):
                    reasons.append(
                        f"EVAL_PATH_CONTAMINATION: source_path={sp!r} overlaps reserved path {res_path!r} ({fam_id})"
                    )
        if referenced_symbols:
            overlap = sorted(set(referenced_symbols) & set(meta.get("reserved_symbols", [])))
            has_app_entry_symbol = any(sym.endswith("_app") for sym in overlap)
            if overlap and (len(overlap) >= 2 or has_app_entry_symbol):
                reasons.append(
                    f"EVAL_SYMBOL_CONTAMINATION: symbols {overlap} overlap reserved family {fam_id}"
                )
    return (len(reasons) == 0), reasons


# ---------------------------------------------------------------------------
# Held-Out Task Specifications & Reference Solutions (`m4_held_out_v1`)
# ---------------------------------------------------------------------------


class HeldOutTaskDefinition(BaseModel):
    model_config = ConfigDict(frozen=True)

    spec: CodingTaskSpec
    expected_appid: str
    expected_entry_point: str
    reference_files: dict[str, str]
    design_notes: str


# Task 1: Notification Service Vibro Alert (`eval_family_notification_vibro_led`)
HO_01_FAM = """App(
    appid="vibro_alert_app",
    name="Vibro Alert Counter",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="vibro_alert_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui", "notification"],
)
"""

HO_01_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <notification/notification.h>
#include <notification/notification_messages.h>
#include <stdio.h>

typedef struct {
    uint32_t alert_count;
    FuriMessageQueue* queue;
} VibroAlertState;

static void vibro_alert_draw_cb(Canvas* canvas, void* ctx) {
    VibroAlertState* st = (VibroAlertState*)ctx;
    char buf[32];
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 4, 16, "Vibro Alert Tester");
    canvas_set_font(canvas, FontSecondary);
    snprintf(buf, sizeof(buf), "Alerts sent: %lu", (unsigned long)st->alert_count);
    canvas_draw_str(canvas, 4, 34, buf);
    canvas_draw_str(canvas, 4, 52, "OK: Vibro | Back: Exit");
}

static void vibro_alert_input_cb(InputEvent* ev, void* ctx) {
    VibroAlertState* st = (VibroAlertState*)ctx;
    furi_message_queue_put(st->queue, ev, 0);
}

int32_t vibro_alert_app(void* p) {
    UNUSED(p);
    VibroAlertState st = {.alert_count = 0, .queue = NULL};
    st.queue = furi_message_queue_alloc(8, sizeof(InputEvent));

    ViewPort* vp = view_port_alloc();
    view_port_draw_callback_set(vp, vibro_alert_draw_cb, &st);
    view_port_input_callback_set(vp, vibro_alert_input_cb, &st);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, vp, GuiLayerFullscreen);

    NotificationApp* notifications = furi_record_open(RECORD_NOTIFICATION);

    InputEvent ev;
    while(furi_message_queue_get(st.queue, &ev, FuriWaitForever) == FuriStatusOk) {
        if(ev.type == InputTypeShort) {
            if(ev.key == InputKeyOk) {
                notification_message(notifications, &sequence_single_vibro);
                st.alert_count++;
                view_port_update(vp);
            } else if(ev.key == InputKeyBack) {
                break;
            }
        }
    }

    furi_record_close(RECORD_NOTIFICATION);
    gui_remove_view_port(gui, vp);
    view_port_free(vp);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(st.queue);
    return 0;
}
"""

# Task 2: Storage SD Status Logger (`eval_family_storage_file_io`)
HO_02_FAM = """App(
    appid="sd_status_logger",
    name="SD Status Logger",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="sd_status_logger_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui", "storage"],
)
"""

HO_02_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <storage/storage.h>
#include <string.h>

typedef struct {
    bool write_ok;
    FuriMessageQueue* queue;
} LoggerState;

static void logger_draw_cb(Canvas* canvas, void* ctx) {
    LoggerState* st = (LoggerState*)ctx;
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 4, 18, "SD Status Logger");
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 4, 36, st->write_ok ? "Log written OK" : "Log write failed");
}

static void logger_input_cb(InputEvent* ev, void* ctx) {
    LoggerState* st = (LoggerState*)ctx;
    furi_message_queue_put(st->queue, ev, 0);
}

int32_t sd_status_logger_app(void* p) {
    UNUSED(p);
    LoggerState st = {.write_ok = false, .queue = NULL};
    st.queue = furi_message_queue_alloc(8, sizeof(InputEvent));

    Storage* storage = furi_record_open(RECORD_STORAGE);
    File* file = storage_file_alloc(storage);
    if(storage_file_open(file, APP_DATA_PATH("status.log"), FSAM_WRITE, FSOM_CREATE_ALWAYS)) {
        const char* payload = "STATUS=READY\\n";
        uint16_t written = storage_file_write(file, payload, strlen(payload));
        st.write_ok = (written == strlen(payload));
    }
    storage_file_close(file);
    storage_file_free(file);
    furi_record_close(RECORD_STORAGE);

    ViewPort* vp = view_port_alloc();
    view_port_draw_callback_set(vp, logger_draw_cb, &st);
    view_port_input_callback_set(vp, logger_input_cb, &st);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, vp, GuiLayerFullscreen);

    InputEvent ev;
    while(furi_message_queue_get(st.queue, &ev, FuriWaitForever) == FuriStatusOk) {
        if(ev.type == InputTypeShort && ev.key == InputKeyBack) {
            break;
        }
    }

    gui_remove_view_port(gui, vp);
    view_port_free(vp);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(st.queue);
    return 0;
}
"""

# Task 3: FuriStreamBuffer Byte Pipe (`eval_family_furi_stream_buffer`)
HO_03_FAM = """App(
    appid="stream_pipe_app",
    name="Stream Pipe Monitor",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="stream_pipe_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui"],
)
"""

HO_03_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <stdio.h>

typedef struct {
    size_t bytes_received;
    FuriMessageQueue* queue;
} StreamPipeState;

static void stream_pipe_draw_cb(Canvas* canvas, void* ctx) {
    StreamPipeState* st = (StreamPipeState*)ctx;
    char buf[32];
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 4, 18, "FuriStreamBuffer");
    canvas_set_font(canvas, FontSecondary);
    snprintf(buf, sizeof(buf), "Bytes read: %u", (unsigned int)st->bytes_received);
    canvas_draw_str(canvas, 4, 36, buf);
}

static void stream_pipe_input_cb(InputEvent* ev, void* ctx) {
    StreamPipeState* st = (StreamPipeState*)ctx;
    furi_message_queue_put(st->queue, ev, 0);
}

int32_t stream_pipe_app(void* p) {
    UNUSED(p);
    StreamPipeState st = {.bytes_received = 0, .queue = NULL};
    st.queue = furi_message_queue_alloc(8, sizeof(InputEvent));

    FuriStreamBuffer* stream = furi_stream_buffer_alloc(32, 1);
    const uint8_t tx_buf[4] = {0x46, 0x5A, 0x01, 0x02};
    uint8_t rx_buf[4] = {0};
    furi_stream_buffer_send(stream, tx_buf, sizeof(tx_buf), 0);
    st.bytes_received = furi_stream_buffer_receive(stream, rx_buf, sizeof(rx_buf), 0);
    furi_stream_buffer_free(stream);

    ViewPort* vp = view_port_alloc();
    view_port_draw_callback_set(vp, stream_pipe_draw_cb, &st);
    view_port_input_callback_set(vp, stream_pipe_input_cb, &st);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, vp, GuiLayerFullscreen);

    InputEvent ev;
    while(furi_message_queue_get(st.queue, &ev, FuriWaitForever) == FuriStatusOk) {
        if(ev.type == InputTypeShort && ev.key == InputKeyBack) {
            break;
        }
    }

    gui_remove_view_port(gui, vp);
    view_port_free(vp);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(st.queue);
    return 0;
}
"""

# Task 4: Repair DialogEx Confirmation App (`eval_family_gui_dialog_ex`)
HO_04_FAM = """App(
    appid="broken_dialog_app",
    name="DialogEx Repair App",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="broken_dialog_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui"],
)
"""

HO_04_INITIAL_C = """#include <furi.h>
#include <gui/gui.h>
#include <gui/view_dispatcher.h>
#include <gui/modules/dialog_ex.h>

static uint32_t dialog_nav_exit_cb(void* ctx) {
    UNUSED(ctx);
    return VIEW_NONE;
}

static void dialog_result_cb(DialogExResult result, void* ctx) {
    ViewDispatcher* vd = (ViewDispatcher*)ctx;
    if(result == DialogExResultLeft || result == DialogExResultRight) {
        view_dispatcher_stop(vd);
    }
}

int32_t broken_dialog_app(void* p) {
    UNUSED(p);
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewDispatcher* vd = view_dispatcher_alloc();
    DialogEx* dialog = dialog_ex_alloc();

    // BUG 1: Hallucinated API dialog_ex_set_title (Momentum SDK uses dialog_ex_set_header with 6 args)
    dialog_ex_set_title(dialog, "Confirm Action?");
    dialog_ex_set_left_button_text(dialog, "Cancel");
    dialog_ex_set_right_button_text(dialog, "OK");
    dialog_ex_set_context(dialog, vd);
    dialog_ex_set_result_callback(dialog, dialog_result_cb);

    View* view = dialog_ex_get_view(dialog);
    view_set_previous_callback(view, dialog_nav_exit_cb);

    view_dispatcher_add_view(vd, 0, view);
    // BUG 2: Missing ViewDispatcherTypeFullscreen third argument to view_dispatcher_attach_to_gui
    view_dispatcher_attach_to_gui(vd, gui);
    view_dispatcher_switch_to_view(vd, 0);
    view_dispatcher_run(vd);

    // BUG 3 (FZ_RES_001): Missing view_dispatcher_remove_view(vd, 0) and dialog_ex_free(dialog)
    view_dispatcher_free(vd);
    furi_record_close(RECORD_GUI);
    return 0;
}
"""

HO_04_REPAIRED_C = """#include <furi.h>
#include <gui/gui.h>
#include <gui/view_dispatcher.h>
#include <gui/modules/dialog_ex.h>

static uint32_t dialog_nav_exit_cb(void* ctx) {
    UNUSED(ctx);
    return VIEW_NONE;
}

static void dialog_result_cb(DialogExResult result, void* ctx) {
    ViewDispatcher* vd = (ViewDispatcher*)ctx;
    if(result == DialogExResultLeft || result == DialogExResultRight) {
        view_dispatcher_stop(vd);
    }
}

int32_t broken_dialog_app(void* p) {
    UNUSED(p);
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewDispatcher* vd = view_dispatcher_alloc();
    DialogEx* dialog = dialog_ex_alloc();

    dialog_ex_set_header(dialog, "Confirm Action?", 64, 12, AlignCenter, AlignCenter);
    dialog_ex_set_left_button_text(dialog, "Cancel");
    dialog_ex_set_right_button_text(dialog, "OK");
    dialog_ex_set_context(dialog, vd);
    dialog_ex_set_result_callback(dialog, dialog_result_cb);

    View* view = dialog_ex_get_view(dialog);
    view_set_previous_callback(view, dialog_nav_exit_cb);

    view_dispatcher_add_view(vd, 0, view);
    view_dispatcher_attach_to_gui(vd, gui, ViewDispatcherTypeFullscreen);
    view_dispatcher_switch_to_view(vd, 0);
    view_dispatcher_run(vd);

    view_dispatcher_remove_view(vd, 0);
    dialog_ex_free(dialog);
    view_dispatcher_free(vd);
    furi_record_close(RECORD_GUI);
    return 0;
}
"""

# Task 5: Repair Private Storage Dir API & Early-Return Leak (`eval_family_storage_dir_walk_repair`)
HO_05_FAM = """App(
    appid="broken_dir_scanner",
    name="Directory Scanner Repair",
    apptype=FlipperAppType.EXTERNAL,
    entry_point="broken_dir_scanner_app",
    stack_size=1024,
    fap_category="Tools",
    requires=["gui", "storage"],
)
"""

HO_05_INITIAL_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <storage/storage.h>

int32_t broken_dir_scanner_app(void* p) {
    UNUSED(p);
    Storage* storage = furi_record_open(RECORD_STORAGE);
    File* dir = storage_file_alloc(storage);

    // BUG 1: Wrong argument count to storage_dir_open (only takes File* and const char* path)
    if(!storage_dir_open(dir, "/ext", FSAM_READ)) {
        // BUG 2 (FZ_RES_002): Early return leaks `dir` and `RECORD_STORAGE`
        return -1;
    }

    // BUG 3: Private internal API storage_dir_rewind is not exported to external FAPs
    storage_dir_rewind(dir);

    storage_dir_close(dir);
    storage_file_free(dir);
    furi_record_close(RECORD_STORAGE);
    return 0;
}
"""

HO_05_REPAIRED_C = """#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <storage/storage.h>

int32_t broken_dir_scanner_app(void* p) {
    UNUSED(p);
    Storage* storage = furi_record_open(RECORD_STORAGE);
    File* dir = storage_file_alloc(storage);

    if(storage_dir_open(dir, "/ext")) {
        storage_dir_close(dir);
        if(storage_dir_open(dir, "/ext")) {
            storage_dir_close(dir);
        }
    }

    storage_file_free(dir);
    furi_record_close(RECORD_STORAGE);
    return 0;
}
"""


HELD_OUT_TASKS: tuple[HeldOutTaskDefinition, ...] = (
    HeldOutTaskDefinition(
        spec=CodingTaskSpec(
            task_id="m4_ho_01_notification_vibro_alert",
            title="Synthesize Notification Service Vibro Alert App",
            task_kind="synthesis",
            task_family="eval_family_notification_vibro_led",
            user_prompt=(
                "Create a complete external Flipper Zero application in the workspace with two files:\n"
                "1. `application.fam` with `appid=\"vibro_alert_app\"`, `apptype=FlipperAppType.EXTERNAL`, "
                "`entry_point=\"vibro_alert_app\"`, `stack_size=1024`, `fap_category=\"Tools\"`, and `requires=[\"gui\", \"notification\"]`.\n"
                "2. `vibro_alert_app.c` implementing `int32_t vibro_alert_app(void* p)` that:\n"
                "   - Opens `RECORD_GUI` and `RECORD_NOTIFICATION`.\n"
                "   - Uses `ViewPort` (`view_port_alloc`, `view_port_draw_callback_set`, `view_port_input_callback_set`, `view_port_free`) "
                "and `FuriMessageQueue` (`furi_message_queue_alloc`, `furi_message_queue_get`, `furi_message_queue_free`).\n"
                "   - When `InputKeyOk` is pressed, triggers a single vibration alert via `notification_message(notifications, &sequence_single_vibro)`.\n"
                "   - Exits cleanly when `InputKeyBack` is pressed and releases all acquired records, viewports, and queues.\n"
                "Compile with `compile_with_ufbt` to verify a `.fap` binary is produced with zero compiler or resource-lifecycle errors."
            ),
            initial_files={},
            required_files=["application.fam", "vibro_alert_app.c"],
            required_c_symbols=[
                "vibro_alert_app",
                "RECORD_NOTIFICATION",
                "notification_message",
                "sequence_single_vibro",
                "view_port_alloc",
                "view_port_free",
                "gui_add_view_port",
                "gui_remove_view_port",
                "furi_record_open",
                "furi_record_close",
                "furi_message_queue_alloc",
                "furi_message_queue_free",
            ],
            forbidden_c_symbols=["furi_delay_ms"],
            require_clean_resource_diagnostics=True,
        ),
        expected_appid="vibro_alert_app",
        expected_entry_point="vibro_alert_app",
        reference_files={"application.fam": HO_01_FAM, "vibro_alert_app.c": HO_01_C},
        design_notes="Tests NotificationApp record usage and sequence_single_vibro header lookup without leaking RECORD_NOTIFICATION.",
    ),
    HeldOutTaskDefinition(
        spec=CodingTaskSpec(
            task_id="m4_ho_02_storage_sd_status_logger",
            title="Synthesize Storage SD Card File Logger App",
            task_kind="synthesis",
            task_family="eval_family_storage_file_io",
            user_prompt=(
                "Create a complete external Flipper Zero application in the workspace with two files:\n"
                "1. `application.fam` with `appid=\"sd_status_logger\"`, `apptype=FlipperAppType.EXTERNAL`, "
                "`entry_point=\"sd_status_logger_app\"`, `stack_size=1024`, `fap_category=\"Tools\"`, and `requires=[\"gui\", \"storage\"]`.\n"
                "2. `sd_status_logger.c` implementing `int32_t sd_status_logger_app(void* p)` that:\n"
                "   - Opens `RECORD_STORAGE`, allocates a `File*` with `storage_file_alloc`, opens `APP_DATA_PATH(\"status.log\")` "
                "using `storage_file_open` with `FSAM_WRITE` and `FSOM_CREATE_ALWAYS`, writes a status string using `storage_file_write`, "
                "and closes/frees the file and `RECORD_STORAGE` (`storage_file_close`, `storage_file_free`, `furi_record_close(RECORD_STORAGE)`).\n"
                "   - Displays a `ViewPort` on `RECORD_GUI` and waits on a `FuriMessageQueue` until `InputKeyBack` is pressed.\n"
                "   - Releases `gui_remove_view_port`, `view_port_free`, `furi_record_close(RECORD_GUI)`, and `furi_message_queue_free` before returning 0.\n"
                "Compile with `compile_with_ufbt` to verify a `.fap` binary is produced with zero compiler or resource-lifecycle errors."
            ),
            initial_files={},
            required_files=["application.fam", "sd_status_logger.c"],
            required_c_symbols=[
                "sd_status_logger_app",
                "RECORD_STORAGE",
                "storage_file_alloc",
                "storage_file_open",
                "FSAM_WRITE",
                "FSOM_CREATE_ALWAYS",
                "storage_file_write",
                "storage_file_close",
                "storage_file_free",
                "view_port_alloc",
                "view_port_free",
                "furi_record_open",
                "furi_record_close",
            ],
            forbidden_c_symbols=["fopen", "fclose", "furi_delay_ms"],
            require_clean_resource_diagnostics=True,
        ),
        expected_appid="sd_status_logger",
        expected_entry_point="sd_status_logger_app",
        reference_files={"application.fam": HO_02_FAM, "sd_status_logger.c": HO_02_C},
        design_notes="Tests Storage File API (storage_file_alloc/open/write/close/free) and FSAM_WRITE/FSOM_CREATE_ALWAYS constants.",
    ),
    HeldOutTaskDefinition(
        spec=CodingTaskSpec(
            task_id="m4_ho_03_stream_buffer_byte_pipe",
            title="Synthesize FuriStreamBuffer Byte Pipe Monitor App",
            task_kind="synthesis",
            task_family="eval_family_furi_stream_buffer",
            user_prompt=(
                "Create a complete external Flipper Zero application in the workspace with two files:\n"
                "1. `application.fam` with `appid=\"stream_pipe_app\"`, `apptype=FlipperAppType.EXTERNAL`, "
                "`entry_point=\"stream_pipe_app\"`, `stack_size=1024`, `fap_category=\"Tools\"`, and `requires=[\"gui\"]`.\n"
                "2. `stream_pipe_app.c` implementing `int32_t stream_pipe_app(void* p)` that:\n"
                "   - Allocates a `FuriStreamBuffer*` via `furi_stream_buffer_alloc`, sends bytes with `furi_stream_buffer_send`, "
                "receives bytes with `furi_stream_buffer_receive`, and frees the buffer with `furi_stream_buffer_free`.\n"
                "   - Displays a `ViewPort` on `RECORD_GUI` showing the received byte count and waits on a `FuriMessageQueue` until `InputKeyBack` is pressed.\n"
                "   - Releases all GUI and queue resources cleanly before returning 0.\n"
                "Compile with `compile_with_ufbt` to verify a `.fap` binary is produced with zero compiler or resource-lifecycle errors."
            ),
            initial_files={},
            required_files=["application.fam", "stream_pipe_app.c"],
            required_c_symbols=[
                "stream_pipe_app",
                "furi_stream_buffer_alloc",
                "furi_stream_buffer_send",
                "furi_stream_buffer_receive",
                "furi_stream_buffer_free",
                "view_port_alloc",
                "view_port_free",
                "gui_add_view_port",
                "gui_remove_view_port",
                "furi_record_open",
                "furi_record_close",
            ],
            forbidden_c_symbols=["xStreamBufferCreate", "furi_delay_ms"],
            require_clean_resource_diagnostics=True,
        ),
        expected_appid="stream_pipe_app",
        expected_entry_point="stream_pipe_app",
        reference_files={"application.fam": HO_03_FAM, "stream_pipe_app.c": HO_03_C},
        design_notes="Tests FuriStreamBuffer parameter signatures and lifecycle pairing.",
    ),
    HeldOutTaskDefinition(
        spec=CodingTaskSpec(
            task_id="m4_ho_04_repair_dialog_ex_confirm",
            title="Repair DialogEx Confirmation App (Hallucinated Signature + ViewDispatcher Attach + Resource Leak)",
            task_kind="repair",
            task_family="eval_family_gui_dialog_ex",
            user_prompt=(
                "The workspace contains a broken Flipper Zero application (`application.fam` and `broken_dialog_app.c`).\n"
                "Inspect `broken_dialog_app.c`, run `compile_with_ufbt` to see the compiler and resource-lifecycle diagnostics, and repair the file:\n"
                "1. Replace the invalid `dialog_ex_set_title` call with the valid Momentum SDK `dialog_ex_set_header` function (including coordinates and alignments).\n"
                "2. Fix the `view_dispatcher_attach_to_gui` call so it passes the required `ViewDispatcherTypeFullscreen` argument.\n"
                "3. Ensure `view_dispatcher_remove_view(vd, 0)` and `dialog_ex_free(dialog)` are called during teardown before `view_dispatcher_free(vd)`.\n"
                "Run `compile_with_ufbt` to verify that a `.fap` binary is built with zero compiler errors and zero resource findings."
            ),
            initial_files={
                "application.fam": HO_04_FAM,
                "broken_dialog_app.c": HO_04_INITIAL_C,
            },
            required_files=["application.fam", "broken_dialog_app.c"],
            required_c_symbols=[
                "broken_dialog_app",
                "dialog_ex_alloc",
                "dialog_ex_set_header",
                "dialog_ex_free",
                "view_dispatcher_attach_to_gui",
                "ViewDispatcherTypeFullscreen",
                "view_dispatcher_remove_view",
                "furi_record_close",
            ],
            forbidden_c_symbols=["dialog_ex_set_title"],
            require_clean_resource_diagnostics=True,
        ),
        expected_appid="broken_dialog_app",
        expected_entry_point="broken_dialog_app",
        reference_files={"application.fam": HO_04_FAM, "broken_dialog_app.c": HO_04_REPAIRED_C},
        design_notes="Tests multi-defect repair of DialogEx and ViewDispatcher API signatures and resource cleanup.",
    ),
    HeldOutTaskDefinition(
        spec=CodingTaskSpec(
            task_id="m4_ho_05_repair_private_storage_api_and_leak",
            title="Repair Directory Scanner App (Private storage_dir_rewind API + Arity + Early-Return Leak)",
            task_kind="repair",
            task_family="eval_family_storage_dir_walk_repair",
            user_prompt=(
                "The workspace contains a broken Flipper Zero application (`application.fam` and `broken_dir_scanner.c`).\n"
                "Inspect `broken_dir_scanner.c`, run `compile_with_ufbt`, and repair all compiler, SDK-compatibility, and resource-lifecycle errors:\n"
                "1. Fix the `storage_dir_open` call signature (check the Momentum SDK signature for `storage_dir_open`).\n"
                "2. Remove the call to the private unexported symbol `storage_dir_rewind` and use exported `storage_dir_close` / `storage_dir_open` instead.\n"
                "3. Eliminate the early-return resource leak (`FZ_RES_002`) so `storage_file_free(dir)` and `furi_record_close(RECORD_STORAGE)` always execute before returning.\n"
                "Run `compile_with_ufbt` to verify that a `.fap` binary is built with zero compiler errors and zero resource findings."
            ),
            initial_files={
                "application.fam": HO_05_FAM,
                "broken_dir_scanner.c": HO_05_INITIAL_C,
            },
            required_files=["application.fam", "broken_dir_scanner.c"],
            required_c_symbols=[
                "broken_dir_scanner_app",
                "storage_file_alloc",
                "storage_dir_open",
                "storage_dir_close",
                "storage_file_free",
                "furi_record_open",
                "furi_record_close",
            ],
            forbidden_c_symbols=["storage_dir_rewind"],
            require_clean_resource_diagnostics=True,
        ),
        expected_appid="broken_dir_scanner",
        expected_entry_point="broken_dir_scanner_app",
        reference_files={"application.fam": HO_05_FAM, "broken_dir_scanner.c": HO_05_REPAIRED_C},
        design_notes="Directly tests remediation of private SDK symbol storage_dir_rewind and FZ_RES_002 early-return leak.",
    ),
)


# ---------------------------------------------------------------------------
# SDK API Compatibility & Hallucination Auditor for Generated C Code
# ---------------------------------------------------------------------------

_SDK_CALLEE_PREFIXES: tuple[str, ...] = (
    "furi_",
    "gui_",
    "view_",
    "canvas_",
    "storage_",
    "notification_",
    "dialog_",
    "submenu_",
    "widget_",
    "popup_",
    "text_input_",
    "byte_input_",
    "variable_item_",
    "flipper_format_",
    "subghz_",
    "nfc_",
    "infrared_",
    "bt_",
    "expansion_",
    "locale_",
    "loader_",
    "power_",
    "dolphin_",
)


class SdkSymbolOracle:
    """Checks C function call identifiers against `targets/f7/api_symbols.csv` and indexed SDK macros/inlines."""

    def __init__(self, db_path: Path = DEFAULT_SQLITE_PATH):
        pin = load_firmware_pin()
        mom_root = pin.momentum.resolve_path(PROJECT_ROOT)
        csv_path = mom_root / "targets" / "f7" / "api_symbols.csv"
        self.compat = parse_api_symbols_csv(csv_path.read_text(encoding="utf-8"))

        # Also load exported header macros/inlines from the SQLite index so valid SDK macros
        # (like `furi_ms_to_ticks`, `furi_assert`, `APP_DATA_PATH`, `UNUSED`) are recognized.
        self.known_sdk_macros_and_inlines: set[str] = {
            "UNUSED",
            "COUNT_OF",
            "MIN",
            "MAX",
            "ABS",
            "CLAMP",
            "APP_DATA_PATH",
            "APP_ASSETS_PATH",
            "EXT_PATH",
            "INT_PATH",
            "furi_assert",
            "furi_check",
            "furi_crash",
            "FURI_LOG_I",
            "FURI_LOG_W",
            "FURI_LOG_E",
            "FURI_LOG_D",
            "FURI_LOG_T",
        }
        if db_path.is_file():
            con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            try:
                for (sym,) in con.execute(
                    "SELECT DISTINCT cds.symbol FROM chunk_defined_symbols cds "
                    "WHERE cds.export_status = 'exported' OR cds.header_exported_in_sdk = 1"
                ):
                    self.known_sdk_macros_and_inlines.add(str(sym))
            finally:
                con.close()

    def extract_c_callees(self, c_text: str) -> list[str]:
        """Extract all function call identifier names from C source using tree-sitter-c."""
        src = c_text.encode("utf-8", errors="replace")
        tree = _C_PARSER.parse(src)
        callees: list[str] = []

        def walk(node: Node) -> None:
            if node.type == "comment":
                return
            if node.type == "call_expression":
                fn_node = node.child_by_field_name("function")
                if fn_node is not None and fn_node.type == "identifier":
                    callees.append(src[fn_node.start_byte : fn_node.end_byte].decode("utf-8", errors="replace"))
            for child in node.children:
                walk(child)

        walk(tree.root_node)
        return callees

    def audit_c_code_api_calls(self, c_text: str) -> dict[str, Any]:
        """Audit C source code for private or hallucinated/unknown Flipper SDK function calls."""
        callees = self.extract_c_callees(c_text)
        local_fn_defs: set[str] = set()
        src = c_text.encode("utf-8", errors="replace")
        tree = _C_PARSER.parse(src)
        for child in tree.root_node.children:
            if child.type == "function_definition":
                decl = child.child_by_field_name("declarator")
                while decl is not None:
                    if decl.type == "identifier":
                        local_fn_defs.add(src[decl.start_byte : decl.end_byte].decode("utf-8", errors="replace"))
                        break
                    decl = decl.child_by_field_name("declarator")

        private_calls: list[str] = []
        hallucinated_sdk_calls: list[str] = []
        exported_sdk_calls: list[str] = []

        for fn in callees:
            if fn in local_fn_defs:
                continue
            status = self.compat.get_symbol_status(fn)
            if status is ExportStatus.EXPLICITLY_PRIVATE:
                private_calls.append(fn)
            elif status is ExportStatus.EXPORTED or fn in self.known_sdk_macros_and_inlines:
                exported_sdk_calls.append(fn)
            elif fn.startswith(_SDK_CALLEE_PREFIXES):
                hallucinated_sdk_calls.append(fn)

        return {
            "total_call_sites": len(callees),
            "exported_sdk_calls": sorted(set(exported_sdk_calls)),
            "private_sdk_calls": sorted(set(private_calls)),
            "hallucinated_sdk_calls": sorted(set(hallucinated_sdk_calls)),
            "unavailable_api_calls": sorted(set(private_calls) | set(hallucinated_sdk_calls)),
            "unavailable_api_count": len(set(private_calls) | set(hallucinated_sdk_calls)),
        }


# ---------------------------------------------------------------------------
# Independent Task Verification & Trace Analysis
# ---------------------------------------------------------------------------


def verify_held_out_task_feasibility(
    tasks: tuple[HeldOutTaskDefinition, ...] = HELD_OUT_TASKS,
    oracle: SdkSymbolOracle | None = None,
) -> dict[str, Any]:
    """Compile every held-out task's reference solution (and broken initial state for repair tasks) with ufbt."""
    oracle = oracle or SdkSymbolOracle()
    report: dict[str, Any] = {"all_reference_solutions_verified": True, "tasks": {}}

    for td in tasks:
        spec = td.spec
        with tempfile.TemporaryDirectory(prefix=f"flipperdev_m4_ref_{spec.task_id}_") as tmp:
            ws = Path(tmp)
            executor = HarnessToolExecutor(ws)
            try:
                for rel, content in td.reference_files.items():
                    executor.sandbox.write_file(rel, content, overwrite=True)

                fam_apps = parse_fam_source(td.reference_files["application.fam"], "application.fam")
                fam_ok = (
                    len(fam_apps) == 1
                    and fam_apps[0].appid == td.expected_appid
                    and fam_apps[0].entry_point == td.expected_entry_point
                )

                snap, _ = evaluate_workspace_verification(
                    spec, executor, force_compile_if_stale=True
                )
                c_text = "\n".join(
                    v for k, v in td.reference_files.items() if k.endswith(".c")
                )
                api_audit = oracle.audit_c_code_api_calls(c_text)

                initial_broken_confirmed = True
                if spec.task_kind == "repair":
                    with tempfile.TemporaryDirectory(prefix=f"flipperdev_m4_init_{spec.task_id}_") as init_tmp:
                        init_ws = Path(init_tmp)
                        init_exec = HarnessToolExecutor(init_ws)
                        try:
                            for rel, content in spec.initial_files.items():
                                init_exec.sandbox.write_file(rel, content, overwrite=True)
                            init_snap, _ = evaluate_workspace_verification(
                                spec, init_exec, force_compile_if_stale=True
                            )
                            init_c = "\n".join(v for k, v in spec.initial_files.items() if k.endswith(".c"))
                            init_api = oracle.audit_c_code_api_calls(init_c)
                            initial_broken_confirmed = (not init_snap.verified_pass) or (
                                init_api["unavailable_api_count"] > 0
                            )
                        finally:
                            init_exec.close()

                passed = (
                    fam_ok
                    and snap.verified_pass
                    and api_audit["unavailable_api_count"] == 0
                    and initial_broken_confirmed
                )
                if not passed:
                    report["all_reference_solutions_verified"] = False

                report["tasks"][spec.task_id] = {
                    "task_family": spec.task_family,
                    "task_kind": spec.task_kind,
                    "fam_valid": fam_ok,
                    "reference_verified_pass": snap.verified_pass,
                    "reference_fap_artifacts": snap.fap_artifacts,
                    "reference_unavailable_apis": api_audit["unavailable_api_calls"],
                    "initial_broken_confirmed": initial_broken_confirmed,
                    "passed_feasibility_gate": passed,
                }
            finally:
                executor.close()

    return report


def analyze_agent_run_trace(
    run_result: AgentRunResult,
    workspace_dir: Path,
    td: HeldOutTaskDefinition,
    oracle: SdkSymbolOracle,
) -> dict[str, Any]:
    """Extract detailed telemetry from `trace.jsonl` and final workspace for the A/B scorecard."""
    trace_path = Path(run_result.trace_jsonl_path)
    steps = [
        json.loads(line)
        for line in trace_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    compile_attempts = 0
    first_build_succeeded: bool | None = None
    rag_queries_issued = 0
    retrieved_chunk_ids: list[str] = []
    compiler_errors_encountered: list[str] = []
    trajectory_unavailable_apis: set[str] = set()
    trajectory_private_apis: set[str] = set()
    trajectory_hallucinated_apis: set[str] = set()

    for step in steps:
        actions = step.get("harness_actions") or []
        observations = step.get("environment_observations") or []

        for act in actions:
            if act.get("tool_name") == "write_file" and act.get("permission_status") == "PERMITTED":
                vargs = act.get("validated_arguments") or {}
                rel = str(vargs.get("rel_path") or "")
                content = str(vargs.get("content") or "")
                if rel.endswith((".c", ".h")):
                    audit = oracle.audit_c_code_api_calls(content)
                    trajectory_unavailable_apis.update(audit["unavailable_api_calls"])
                    trajectory_private_apis.update(audit["private_sdk_calls"])
                    trajectory_hallucinated_apis.update(audit["hallucinated_sdk_calls"])

        for obs in observations:
            tname = obs.get("tool_name")
            if tname in ("search_api_symbols", "search_firmware_docs") and obs.get("success"):
                rag_queries_issued += 1
                retrieved_chunk_ids.extend(obs.get("retrieved_chunk_ids") or [])
            elif tname == "compile_with_ufbt":
                compile_attempts += 1
                out_sum = obs.get("output_summary") or {}
                binfo = out_sum.get("build") or {}
                bsucc = bool(binfo.get("success"))
                if first_build_succeeded is None:
                    first_build_succeeded = bsucc
                for diag in binfo.get("diagnostics") or []:
                    if diag.get("severity") in ("error", "fatal error"):
                        compiler_errors_encountered.append(str(diag.get("message") or ""))

    # Audit final workspace C files and application.fam
    final_c_text = ""
    for p in sorted(workspace_dir.rglob("*.c")):
        if not any(part in ("build", "dist", ".ufbt") for part in p.relative_to(workspace_dir).parts):
            final_c_text += "\n" + p.read_text(encoding="utf-8", errors="replace")

    final_api_audit = oracle.audit_c_code_api_calls(final_c_text) if final_c_text else {
        "exported_sdk_calls": [],
        "private_sdk_calls": [],
        "hallucinated_sdk_calls": [],
        "unavailable_api_calls": [],
        "unavailable_api_count": 0,
    }
    trajectory_unavailable_apis.update(final_api_audit["unavailable_api_calls"])
    trajectory_private_apis.update(final_api_audit["private_sdk_calls"])
    trajectory_hallucinated_apis.update(final_api_audit["hallucinated_sdk_calls"])

    fam_valid = False
    fam_file = workspace_dir / "application.fam"
    if fam_file.is_file():
        try:
            parsed_apps = parse_fam_source(fam_file.read_text(encoding="utf-8", errors="replace"), "application.fam")
            fam_valid = (
                len(parsed_apps) == 1
                and parsed_apps[0].appid == td.expected_appid
                and parsed_apps[0].entry_point == td.expected_entry_point
            )
        except Exception:
            fam_valid = False

    independent_verified_pass = (
        run_result.verified_success
        and fam_valid
        and (final_api_audit["unavailable_api_count"] == 0)
    )

    return {
        "task_id": td.spec.task_id,
        "task_family": td.spec.task_family,
        "task_kind": td.spec.task_kind,
        "stop_reason": run_result.stop_reason.value,
        "verified_pass": independent_verified_pass,
        "harness_verified_pass": run_result.verified_success,
        "fam_manifest_valid": fam_valid,
        "build_succeeded": run_result.final_verification.build_succeeded,
        "first_build_succeeded": bool(first_build_succeeded),
        "compile_attempts": compile_attempts,
        "repair_iterations_used": run_result.repair_iterations_used,
        "iterations_used": run_result.iterations_used,
        "tool_calls_used": run_result.tool_calls_used,
        "rag_queries_issued": rag_queries_issued,
        "retrieved_chunk_ids": list(dict.fromkeys(retrieved_chunk_ids)),
        "fap_artifacts": run_result.final_verification.fap_artifacts,
        "missing_required_files": run_result.final_verification.missing_required_files,
        "missing_required_symbols": run_result.final_verification.missing_required_symbols,
        "forbidden_symbols_present": run_result.final_verification.forbidden_symbols_present,
        "resource_diagnostics_passed": run_result.final_verification.resource_diagnostics_passed,
        "resource_finding_count": run_result.final_verification.resource_finding_count,
        "final_unavailable_api_calls": final_api_audit["unavailable_api_calls"],
        "trajectory_unavailable_api_calls": sorted(trajectory_unavailable_apis),
        "trajectory_private_api_calls": sorted(trajectory_private_apis),
        "trajectory_hallucinated_api_calls": sorted(trajectory_hallucinated_apis),
        "compiler_errors_encountered": compiler_errors_encountered[:10],
        "prompt_tokens": run_result.total_prompt_tokens,
        "completion_tokens": run_result.total_completion_tokens,
        "total_tokens": run_result.total_prompt_tokens + run_result.total_completion_tokens,
        "elapsed_ms": run_result.total_elapsed_ms,
        "trace_jsonl_path": run_result.trace_jsonl_path,
        "trace_summary_path": run_result.trace_summary_path,
    }


def summarize_config_runs(task_records: list[dict[str, Any]], config_label: str, enable_rag: bool) -> dict[str, Any]:
    n = max(len(task_records), 1)
    verified_passes = sum(1 for r in task_records if r["verified_pass"])
    first_build_passes = sum(1 for r in task_records if r["first_build_succeeded"])
    build_passes = sum(1 for r in task_records if r["build_succeeded"])
    tasks_with_unavail = sum(1 for r in task_records if len(r["trajectory_unavailable_api_calls"]) > 0)
    total_unavail = sum(len(r["trajectory_unavailable_api_calls"]) for r in task_records)
    total_private = sum(len(r["trajectory_private_api_calls"]) for r in task_records)
    total_hallucinated = sum(len(r["trajectory_hallucinated_api_calls"]) for r in task_records)
    total_repairs = sum(r["repair_iterations_used"] for r in task_records)
    total_res_findings = sum(r["resource_finding_count"] for r in task_records)
    total_prompt = sum(r["prompt_tokens"] for r in task_records)
    total_completion = sum(r["completion_tokens"] for r in task_records)
    total_elapsed = sum(r["elapsed_ms"] for r in task_records)

    return {
        "configuration": config_label,
        "enable_rag": enable_rag,
        "task_count": len(task_records),
        "verified_pass_count": verified_passes,
        "verified_pass_rate": round(verified_passes / n, 4),
        "first_build_success_count": first_build_passes,
        "first_build_success_rate": round(first_build_passes / n, 4),
        "final_build_success_count": build_passes,
        "final_build_success_rate": round(build_passes / n, 4),
        "total_compile_repairs": total_repairs,
        "mean_compile_repairs": round(total_repairs / n, 4),
        "tasks_with_unavailable_api_suggestions": tasks_with_unavail,
        "total_unavailable_api_calls": total_unavail,
        "total_private_api_calls": total_private,
        "total_hallucinated_api_calls": total_hallucinated,
        "total_resource_findings_final": total_res_findings,
        "mean_iterations_used": round(sum(r["iterations_used"] for r in task_records) / n, 2),
        "mean_tool_calls_used": round(sum(r["tool_calls_used"] for r in task_records) / n, 2),
        "total_rag_queries_issued": sum(r["rag_queries_issued"] for r in task_records),
        "total_prompt_tokens": total_prompt,
        "total_completion_tokens": total_completion,
        "total_tokens": total_prompt + total_completion,
        "mean_elapsed_ms": round(total_elapsed / n, 2),
        "total_elapsed_ms": round(total_elapsed, 2),
        "cost_usd": 0.0,
        "per_task": task_records,
    }


def classify_ab_failure_patterns(
    config_a: dict[str, Any],
    config_b: dict[str, Any],
) -> dict[str, Any]:
    """Identify recurring base-model failure patterns to target in the Milestone 5 pilot dataset."""
    a_by_id = {r["task_id"]: r for r in config_a["per_task"]}
    b_by_id = {r["task_id"]: r for r in config_b["per_task"]}

    resolved_by_rag: list[str] = []
    unresolved_even_with_rag: list[str] = []
    hallucinated_apis_observed: set[str] = set()
    private_apis_observed: set[str] = set()
    missing_symbols_observed: dict[str, list[str]] = {}
    resource_hazards_observed: list[str] = []

    for tid, ra in a_by_id.items():
        rb = b_by_id[tid]
        hallucinated_apis_observed.update(ra["trajectory_hallucinated_api_calls"])
        hallucinated_apis_observed.update(rb["trajectory_hallucinated_api_calls"])
        private_apis_observed.update(ra["trajectory_private_api_calls"])
        private_apis_observed.update(rb["trajectory_private_api_calls"])

        if not ra["verified_pass"] and rb["verified_pass"]:
            resolved_by_rag.append(tid)
        elif not rb["verified_pass"]:
            unresolved_even_with_rag.append(tid)

        for r, cfg in ((ra, "Config_A"), (rb, "Config_B")):
            if r["missing_required_symbols"]:
                missing_symbols_observed[f"{cfg}:{tid}"] = r["missing_required_symbols"]
            if not r["resource_diagnostics_passed"]:
                resource_hazards_observed.append(f"{cfg}:{tid}")

    return {
        "tasks_solved_by_rag_over_no_rag": resolved_by_rag,
        "tasks_failing_even_with_rag": unresolved_even_with_rag,
        "hallucinated_sdk_apis_observed": sorted(hallucinated_apis_observed),
        "private_sdk_apis_observed": sorted(private_apis_observed),
        "missing_required_symbols_by_run": missing_symbols_observed,
        "runs_with_unrepaired_resource_hazards": resource_hazards_observed,
        "pilot_dataset_recommendations": [
            "Bucket A (Native C Apps): Multi-turn tool & compiler-error self-healing trajectories emphasizing complete entry_point loops and symmetrical teardown.",
            "Bucket B (Furi OS & HAL): Exact parameter signatures and enum constants for FuriStreamBuffer, Storage file/dir APIs, Notification sequences, and DialogEx/ViewDispatcher registration.",
            "Bucket C (Protocols & JS SDK): Grounded Momentum protocol/JS examples with explicit SDK export compatibility checks.",
        ],
    }


def run_milestone4_ab_benchmark(
    ollama_model: str = "qwen3.5:4b-mlx",
    traces_root: Path = DEFAULT_M4_TRACES_DIR,
    scorecard_path: Path = DEFAULT_M4_SCORECARD_PATH,
    tasks: tuple[HeldOutTaskDefinition, ...] = HELD_OUT_TASKS,
    budget: AgentBudgetConfig | None = None,
) -> dict[str, Any]:
    """Run all held-out tasks under Config A (no RAG) and Config B (corrected RAG) with the same base model."""
    pin = load_firmware_pin()
    oracle = SdkSymbolOracle()
    budget = budget or AgentBudgetConfig(
        max_iterations=8,
        max_tool_calls=18,
        max_repair_iterations=4,
        max_repeated_identical_failures=3,
        max_total_tokens=32768,
        temperature=0.0,
        max_output_tokens_per_turn=2048,
    )

    feasibility = verify_held_out_task_feasibility(tasks=tasks, oracle=oracle)
    if not feasibility["all_reference_solutions_verified"]:
        raise RuntimeError(f"Held-out task reference feasibility check failed: {feasibility}")

    traces_root.mkdir(parents=True, exist_ok=True)
    config_runs: dict[str, dict[str, Any]] = {}

    for config_key, config_label, enable_rag in (
        ("config_a_no_rag", "Configuration A (Base Model — No RAG)", False),
        ("config_b_with_rag", "Configuration B (Base Model + Corrected Hybrid RAG)", True),
    ):
        task_records: list[dict[str, Any]] = []
        for td in tasks:
            task_trace_dir = traces_root / config_key / td.spec.task_id
            task_ws_dir = task_trace_dir / "workspace"
            if task_ws_dir.exists():
                import shutil
                shutil.rmtree(task_ws_dir)
            task_ws_dir.mkdir(parents=True, exist_ok=True)

            adapter = OllamaNativeAdapter(
                model_name=ollama_model,
                timeout_sec=180.0,
                think=False,
            )
            agent = FlipperCodingAgent(
                adapter=adapter,
                budget=budget,
                use_dense_rag=True,
                enable_rag=enable_rag,
            )
            run_res = agent.run_task(
                td.spec,
                workspace_dir=task_ws_dir,
                trace_dir=task_trace_dir,
            )
            rec = analyze_agent_run_trace(
                run_result=run_res,
                workspace_dir=task_ws_dir,
                td=td,
                oracle=oracle,
            )
            task_records.append(rec)

        config_runs[config_key] = summarize_config_runs(
            task_records=task_records,
            config_label=config_label,
            enable_rag=enable_rag,
        )

    ca = config_runs["config_a_no_rag"]
    cb = config_runs["config_b_with_rag"]
    failure_taxonomy = classify_ab_failure_patterns(ca, cb)

    scorecard = {
        "benchmark_version": HELD_OUT_BENCHMARK_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "firmware_pin": {
            "pin_version": pin.pin_version,
            "momentum_commit": pin.momentum.git_commit,
            "ofw_commit": pin.ofw.git_commit,
            "sdk_api_version": pin.momentum.api_version,
        },
        "base_model": {
            "provider_name": "ollama",
            "model_id": ollama_model,
            "temperature": budget.temperature,
        },
        "budget_config": budget.model_dump(),
        "held_out_task_families": list(HELD_OUT_TASK_FAMILIES.keys()),
        "task_feasibility_verification": feasibility,
        "config_a_no_rag": ca,
        "config_b_with_rag": cb,
        "ab_comparison_summary": {
            "verified_pass_rate_delta_b_minus_a": round(cb["verified_pass_rate"] - ca["verified_pass_rate"], 4),
            "first_build_success_rate_delta_b_minus_a": round(
                cb["first_build_success_rate"] - ca["first_build_success_rate"], 4
            ),
            "final_build_success_rate_delta_b_minus_a": round(
                cb["final_build_success_rate"] - ca["final_build_success_rate"], 4
            ),
            "unavailable_api_calls_delta_b_minus_a": cb["total_unavailable_api_calls"]
            - ca["total_unavailable_api_calls"],
            "mean_compile_repairs_delta_b_minus_a": round(
                cb["mean_compile_repairs"] - ca["mean_compile_repairs"], 4
            ),
        },
        "failure_taxonomy_and_pilot_guidance": failure_taxonomy,
    }

    scorecard_path.parent.mkdir(parents=True, exist_ok=True)
    scorecard_path.write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
    return scorecard


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run Milestone 4 held-out Config A vs Config B coding benchmark.")
    ap.add_argument("--ollama-model", type=str, default="qwen3.5:4b-mlx")
    ap.add_argument("--traces-dir", type=Path, default=DEFAULT_M4_TRACES_DIR)
    ap.add_argument("--output", type=Path, default=DEFAULT_M4_SCORECARD_PATH)
    ap.add_argument("--verify-feasibility-only", action="store_true")
    args = ap.parse_args(argv)

    if args.verify_feasibility_only:
        res = verify_held_out_task_feasibility()
        print(json.dumps(res, indent=2))
        return 0 if res["all_reference_solutions_verified"] else 1

    res = run_milestone4_ab_benchmark(
        ollama_model=args.ollama_model,
        traces_root=args.traces_dir,
        scorecard_path=args.output,
    )
    print(json.dumps(res["ab_comparison_summary"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
