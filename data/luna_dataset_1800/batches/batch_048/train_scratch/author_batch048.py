import hashlib
import json
import pathlib

DATA = pathlib.Path(__file__).resolve().parents[3]
progress = json.loads((DATA / "progress.json").read_text(encoding="utf-8"))
selected = DATA / progress["export"] / "train.jsonl"
parent_id = "b036_train_canvas_scroll_sections"
parent = None
for line in selected.read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    if row.get("candidate_id") == parent_id and row.get("accepted"):
        parent = row
        break
if parent is None:
    raise RuntimeError("selected accepted parent not found")

main_c = r'''#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <stdint.h>

typedef struct {
    uint8_t selected;
    uint8_t first;
    uint8_t visible;
    uint16_t saved;
} ScrollModel;

typedef struct {
    uint8_t selected;
    uint8_t first;
    uint16_t saved;
} RenderSnapshot;

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    ScrollModel model;
    RenderSnapshot last_snapshot;
} AppState;

static const char* const items[10] = {
    "Battery", "Display", "Radio", "Storage", "Buttons",
    "Audio", "Clock", "Power", "About", "Diagnostics",
};

static void apply_event(ScrollModel* model, const InputEvent* event) {
    if(event->type != InputTypeShort) {
        return;
    }
    switch(event->key) {
    case InputKeyUp:
        if(model->selected > 0U) {
            model->selected--;
        }
        break;
    case InputKeyDown:
        if(model->selected < 9U) {
            model->selected++;
        }
        break;
    case InputKeyOk:
        model->saved ^= (uint16_t)(1U << model->selected);
        break;
    default:
        return;
    }
    if(model->selected < model->first) {
        model->first = model->selected;
    } else if(model->selected >= model->first + model->visible) {
        model->first = (uint8_t)(model->selected - model->visible + 1U);
    }
}

static void verify_model_contract(void) {
    ScrollModel model = {.selected = 0U, .first = 0U, .visible = 5U, .saved = 0U};
    InputEvent event = {.key = InputKeyDown, .type = InputTypeShort};
    for(uint8_t i = 0U; i < 6U; i++) {
        apply_event(&model, &event);
    }
    furi_check(model.selected == 6U && model.first == 2U);
    event.key = InputKeyOk;
    apply_event(&model, &event);
    furi_check(model.saved == (1U << 6U));
    event.key = InputKeyUp;
    for(uint8_t i = 0U; i < 6U; i++) {
        apply_event(&model, &event);
    }
    furi_check(model.selected == 0U && model.first == 0U);
    furi_check(model.saved == (1U << 6U));
    for(uint8_t i = 0U; i < 12U; i++) {
        apply_event(&model, &((InputEvent){.key = InputKeyDown, .type = InputTypeShort}));
    }
    furi_check(model.selected == 9U && model.first == 5U);
}

static RenderSnapshot snapshot_model(const ScrollModel* model) {
    RenderSnapshot snapshot = {
        .selected = model->selected,
        .first = model->first,
        .saved = model->saved,
    };
    return snapshot;
}

static void draw_view(Canvas* canvas, void* context) {
    AppState* app = context;
    if(furi_mutex_acquire(app->mutex, 0U) == FuriStatusOk) {
        app->last_snapshot = snapshot_model(&app->model);
        furi_mutex_release(app->mutex);
    }
    const RenderSnapshot snapshot = app->last_snapshot;
    size_t width = canvas_width(canvas);
    size_t height = canvas_height(canvas);
    if(width < 20U || height < 20U) {
        return;
    }
    size_t row_height = 10U;
    size_t top = 14U;
    size_t visible = (height - top) / row_height;
    if(visible == 0U) {
        visible = 1U;
    }
    if(visible > 10U) {
        visible = 10U;
    }
    canvas_clear(canvas);
    canvas_draw_str(canvas, 2U, 8U, "Setup sections");
    for(size_t slot = 0U; slot < visible && snapshot.first + slot < 10U; slot++) {
        uint8_t index = (uint8_t)(snapshot.first + slot);
        size_t y = top + slot * row_height;
        if(index == snapshot.selected) {
            canvas_draw_frame(canvas, 0U, y - 7U, width - 4U, row_height);
        }
        canvas_draw_str(canvas, 3U, y, items[index]);
        if((snapshot.saved & (1U << index)) != 0U) {
            canvas_draw_str(canvas, width - 13U, y, "*");
        }
    }
    canvas_draw_line(canvas, width - 2U, top, width - 2U, height - 2U);
    size_t max_first = 10U - visible;
    size_t thumb_height = height > 20U ? (height - 18U) * visible / 10U : 1U;
    size_t thumb_y = top;
    if(max_first > 0U) {
        thumb_y += (height - 18U - thumb_height) * snapshot.first / max_first;
    }
    canvas_draw_box(canvas, width - 3U, thumb_y, 2U, thumb_height > 0U ? thumb_height : 1U);
}

static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    (void)furi_message_queue_put(app->queue, event, 0U);
}

int32_t b036_train_canvas_scroll_sections_app(void* p) {
    UNUSED(p);
    verify_model_contract();
    AppState app = {
        .model = {.selected = 0U, .first = 0U, .visible = 5U, .saved = 0U},
        .last_snapshot = {.selected = 0U, .first = 0U, .saved = 0U},
    };
    app.queue = furi_message_queue_alloc(32U, sizeof(InputEvent));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_height(viewport, 64U);
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, input_callback, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        InputEvent event;
        if(furi_message_queue_get(app.queue, &event, FuriWaitForever) != FuriStatusOk) {
            break;
        }
        furi_check(furi_mutex_acquire(app.mutex, FuriWaitForever) == FuriStatusOk);
        if(event.key == InputKeyBack && event.type == InputTypeLong) {
            running = false;
        } else {
            apply_event(&app.model, &event);
        }
        furi_check(furi_mutex_release(app.mutex) == FuriStatusOk);
        if(running) {
            view_port_update(viewport);
        }
    }
    gui_remove_view_port(gui, viewport);
    view_port_free(viewport);
    furi_record_close(RECORD_GUI);
    furi_mutex_free(app.mutex);
    furi_message_queue_free(app.queue);
    return 0;
}
'''

candidate_id = "b048_train_refactor_canvas_scroll_snapshot"
base_files = {
    "application.fam": parent["exact_answer_files"]["application.fam"],
    "main.c": parent["exact_answer_files"]["main.c"],
}
answer_files = {"application.fam": base_files["application.fam"], "main.c": main_c}
seed = {
    "candidate_id": candidate_id,
    "bucket": "B",
    "task_category": parent["task_category"],
    "task_family": parent["task_family"],
    "origin_type": parent["origin_type"],
    "source_repo": parent["source_repo"],
    "repo_key": parent["repo_key"],
    "source_paths": parent["source_paths"],
    "git_commit": parent["git_commit"],
    "git_blob_shas": parent["git_blob_shas"],
    "sha256_hashes": parent["sha256_hashes"],
    "license": parent["license"],
    "pin_version": parent["pin_version"],
    "developer_prompt": "Refactor this accepted scroll-section app to separate mutable navigation/bookmark state from the renderer's display snapshot. Preserve all observable behavior: the same ten labels and order; initial selection/top row; Up/Down clamping; OK toggling only the selected bookmark; automatic first-visible-row following the selection; the same visible-row and scroll-thumb calculations; short Back doing nothing; long Back exiting; horizontal ViewPort orientation and 64-pixel height; nonblocking copied input events; and complete detach-before-free cleanup. Keep the model transition function testable independently of GUI drawing, copy a coherent snapshot while holding the app mutex, then render only from a local immutable snapshot after releasing the mutex. When the zero-timeout draw lock cannot be acquired, use the last complete render snapshot. Include a fixed state-sequence oracle: six Downs produce selection 6/first row 2; OK sets only bookmark bit 6; six Ups restore selection 0/first row 0 without clearing the bookmark; repeated Downs clamp at selection 9/first row 5. No performance claim is requested. Return complete files preserving the original app ID, family, split, and source bindings.",
    "architectural_explanation": "The refactor puts navigation and bookmark state in a model, with event transitions isolated from rendering. The GUI callback copies a coherent model snapshot under the mutex and reads only that local snapshot afterward; it retains the last complete snapshot if a nonblocking lock attempt fails. A fixed transition sequence checks the prior selection, scroll-follow, clamp, and bookmark behavior.",
    "exact_answer_files": answer_files,
    "initial_broken_files": {},
}
row = {
    "task_kind": "behavior_preserving_refactor",
    "parent_candidate_id": parent_id,
    "transformation_description": "Replace shared draw_selected/draw_first/draw_saved fields with a navigation model and a renderer-owned immutable snapshot. Extract short-key state transitions into a helper with a fixed behavior oracle, preserve the same labels, navigation bounds, bookmark bits, viewport range calculations, callbacks, and teardown order.",
    "base_files": base_files,
    "generator": {
        "model": "gpt-6-luna",
        "effort": "medium",
        "method": "native_agent_authored",
        "session_id": "01a1894c-a0f5-72f0-a65a-ce26afdba55a",
    },
    "scenario": "Separate scroll model from render snapshot",
    "seed": seed,
    "split": "train",
}

out = DATA / "batches/batch_048/train_candidates.jsonl"
out.write_text(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
