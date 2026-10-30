import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
DATA = ROOT
PROGRESS = json.loads((DATA / "progress.json").read_text(encoding="utf-8"))
SELECTED = DATA / PROGRESS["export"] / "train.jsonl"
SESSION = "01a1894c-a0f5-72f0-a65a-ce26afdba55a"

accepted = {}
for line in SELECTED.read_text(encoding="utf-8").splitlines():
    row = json.loads(line)
    if row.get("accepted"):
        accepted[row["candidate_id"]] = row


TRACE_C = r'''#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <stdint.h>

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t start;
    uint8_t span;
    uint8_t draw_start;
    uint8_t draw_span;
    uint8_t cursor_a;
    uint8_t cursor_b;
    uint8_t draw_cursor_a;
    uint8_t draw_cursor_b;
    uint8_t cursor_count;
    uint8_t draw_cursor_count;
} AppState;

static const int8_t samples[32] = {
    0, 2, 5, 3, -1, -4, -2, 1, 6, 7, 3, 0, -3, -6, -2, 2,
    4, 1, -1, -5, -7, -3, 1, 5, 6, 2, -2, -4, 0, 3, 7, 4,
};

static bool trace_stats(uint8_t first, uint8_t last, int8_t* minimum, int8_t* maximum, int32_t* sum) {
    if(first > last || last >= 32U || minimum == NULL || maximum == NULL || sum == NULL) {
        return false;
    }
    int8_t low = samples[first];
    int8_t high = samples[first];
    int32_t total = 0;
    for(uint8_t i = first; i <= last; i++) {
        if(samples[i] < low) {
            low = samples[i];
        }
        if(samples[i] > high) {
            high = samples[i];
        }
        total += samples[i];
    }
    *minimum = low;
    *maximum = high;
    *sum = total;
    return true;
}

static bool trace_measure(uint8_t cursor_a, uint8_t cursor_b, int8_t* minimum, int8_t* maximum, int32_t* sum) {
    uint8_t first = cursor_a < cursor_b ? cursor_a : cursor_b;
    uint8_t last = cursor_a < cursor_b ? cursor_b : cursor_a;
    return trace_stats(first, last, minimum, maximum, sum);
}

static void clear_cursors(AppState* app) {
    app->cursor_count = 0U;
}

static void verify_known_window(void) {
    int8_t minimum = 0;
    int8_t maximum = 0;
    int32_t sum = 0;
    furi_check(trace_measure(8U, 12U, &minimum, &maximum, &sum));
    furi_check(minimum == -3);
    furi_check(maximum == 7);
    furi_check(sum == 13);
    AppState state = {.start = 4U, .span = 16U, .cursor_a = 8U, .cursor_b = 12U, .cursor_count = 2U};
    clear_cursors(&state);
    furi_check(state.cursor_count == 0U && state.start == 4U && state.span == 16U);
    furi_check(sum / 5 == 2);
    furi_check(trace_measure(12U, 8U, &minimum, &maximum, &sum));
    furi_check(minimum == -3);
    furi_check(maximum == 7);
    furi_check(sum == 13);
}

static void draw_view(Canvas* canvas, void* context) {
    AppState* app = context;
    if(furi_mutex_acquire(app->mutex, 0U) == FuriStatusOk) {
        app->draw_start = app->start;
        app->draw_span = app->span;
        app->draw_cursor_a = app->cursor_a;
        app->draw_cursor_b = app->cursor_b;
        app->draw_cursor_count = app->cursor_count;
        furi_mutex_release(app->mutex);
    }
    uint8_t start = app->draw_start;
    uint8_t span = app->draw_span;
    uint8_t cursor_a = app->draw_cursor_a;
    uint8_t cursor_b = app->draw_cursor_b;
    uint8_t cursor_count = app->draw_cursor_count;
    size_t width = canvas_width(canvas);
    size_t height = canvas_height(canvas);
    if(width < 16U || height < 38U) {
        return;
    }
    canvas_clear(canvas);
    char label[24];
    snprintf(label, sizeof(label), "Trace %u..%u", (unsigned)start, (unsigned)(start + span - 1U));
    canvas_draw_str(canvas, 2U, 8U, label);
    int32_t x0 = 4;
    int32_t y0 = 14;
    size_t plot_width = width - 8U;
    size_t plot_height = height - 32U;
    if(plot_width < 2U || plot_height < 2U) {
        return;
    }
    for(uint8_t i = 1U; i < span; i++) {
        int32_t x1 = x0 + (int32_t)((size_t)(i - 1U) * (plot_width - 1U) / (span - 1U));
        int32_t x2 = x0 + (int32_t)((size_t)i * (plot_width - 1U) / (span - 1U));
        int32_t y1 = y0 + (int32_t)((8 - samples[start + i - 1U]) * (int32_t)(plot_height - 1U) / 16);
        int32_t y2 = y0 + (int32_t)((8 - samples[start + i]) * (int32_t)(plot_height - 1U) / 16);
        canvas_draw_line(canvas, x1, y1, x2, y2);
    }
    if(cursor_count > 0U && cursor_a >= start && cursor_a < start + span) {
        int32_t x = x0 + (int32_t)((size_t)(cursor_a - start) * (plot_width - 1U) / (span - 1U));
        canvas_draw_line(canvas, x, y0, x, y0 + (int32_t)plot_height - 1);
    }
    if(cursor_count > 1U && cursor_b >= start && cursor_b < start + span) {
        int32_t x = x0 + (int32_t)((size_t)(cursor_b - start) * (plot_width - 1U) / (span - 1U));
        canvas_draw_line(canvas, x, y0, x, y0 + (int32_t)plot_height - 1);
    }
    if(cursor_count > 1U) {
        int8_t minimum = 0;
        int8_t maximum = 0;
        int32_t sum = 0;
        if(trace_measure(cursor_a, cursor_b, &minimum, &maximum, &sum)) {
            uint8_t first = cursor_a < cursor_b ? cursor_a : cursor_b;
            uint8_t last = cursor_a < cursor_b ? cursor_b : cursor_a;
            char stats[32];
            int32_t mean = sum / ((int32_t)last - first + 1);
            snprintf(stats, sizeof(stats), "%u-%u lo%d hi%d m%d", (unsigned)first, (unsigned)last, minimum, maximum, mean);
            canvas_draw_str(canvas, 2U, height - 2U, stats);
        }
    } else {
        canvas_draw_str(canvas, 2U, height - 2U, "OK: mark window center");
    }
}

static void process_input(AppState* app, const InputEvent* event) {
    if(event->type != InputTypeShort) {
        return;
    }
    uint8_t old_span = app->span;
    uint8_t center = (uint8_t)(app->start + app->span / 2U);
    if(event->key == InputKeyUp && app->span > 4U) {
        app->span /= 2U;
    } else if(event->key == InputKeyDown && app->span < 32U) {
        app->span *= 2U;
    } else if(event->key == InputKeyLeft) {
        uint8_t step = app->span / 4U;
        if(step == 0U) {
            step = 1U;
        }
        app->start = app->start > step ? (uint8_t)(app->start - step) : 0U;
    } else if(event->key == InputKeyRight) {
        uint8_t step = app->span / 4U;
        if(step == 0U) {
            step = 1U;
        }
        uint8_t max_start = (uint8_t)(32U - app->span);
        app->start = app->start + step > max_start ? max_start : (uint8_t)(app->start + step);
    } else if(event->key == InputKeyOk) {
        uint8_t marked = (uint8_t)(app->start + app->span / 2U);
        if(app->cursor_count == 0U || app->cursor_count >= 2U) {
            app->cursor_a = marked;
            app->cursor_count = 1U;
        } else {
            app->cursor_b = marked;
            app->cursor_count = 2U;
        }
    }
    if(app->span != old_span) {
        app->start = center > app->span / 2U ? (uint8_t)(center - app->span / 2U) : 0U;
        uint8_t max_start = (uint8_t)(32U - app->span);
        if(app->start > max_start) {
            app->start = max_start;
        }
    }
    if(event->key == InputKeyBack) {
        clear_cursors(app);
    }
}

static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    (void)furi_message_queue_put(app->queue, event, 0U);
}

int32_t b036_train_canvas_trace_inspector_app(void* p) {
    UNUSED(p);
    verify_known_window();
    AppState app = {.start = 0U, .span = 16U};
    app.queue = furi_message_queue_alloc(16U, sizeof(InputEvent));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    furi_check(app.queue != NULL && app.mutex != NULL);
    ViewPort* viewport = view_port_alloc();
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
            process_input(&app, &event);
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

HEX_C = r'''#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>

typedef enum {
    MessageInput,
    MessageAscii,
} MessageKind;

typedef struct {
    MessageKind kind;
    union {
        InputEvent input;
        AsciiEvent ascii;
    } event;
} UiMessage;

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    char draft[10];
    char draw_draft[10];
    uint8_t length;
    uint8_t rgba[4];
    uint8_t draw_rgba[4];
    bool has_value;
    bool error;
    bool overflow;
    bool draw_has_value;
    bool draw_error;
} AppState;

static int hex_nibble(uint8_t value) {
    if(value >= '0' && value <= '9') {
        return (int)(value - '0');
    }
    if(value >= 'A' && value <= 'F') {
        return (int)(value - 'A') + 10;
    }
    if(value >= 'a' && value <= 'f') {
        return (int)(value - 'a') + 10;
    }
    return -1;
}

static bool parse_color(const char* text, size_t length, uint8_t rgba[4]) {
    size_t offset = length > 0U && text[0] == '#' ? 1U : 0U;
    size_t digits = length - offset;
    if(digits != 6U && digits != 8U) {
        return false;
    }
    uint8_t staged[4] = {0U, 0U, 0U, 0xFFU};
    size_t components = digits / 2U;
    for(size_t i = 0U; i < components; i++) {
        int high = hex_nibble((uint8_t)text[offset + i * 2U]);
        int low = hex_nibble((uint8_t)text[offset + i * 2U + 1U]);
        if(high < 0 || low < 0) {
            return false;
        }
        staged[i] = (uint8_t)((high << 4) | low);
    }
    memcpy(rgba, staged, sizeof(staged));
    return true;
}

static void verify_color_parser(void) {
    uint8_t value[4] = {0U, 0U, 0U, 0U};
    furi_check(parse_color("12A0ff", 6U, value));
    furi_check(value[0] == 0x12U && value[1] == 0xA0U && value[2] == 0xFFU && value[3] == 0xFFU);
    furi_check(parse_color("#12a0Ff7E", 9U, value));
    furi_check(value[0] == 0x12U && value[1] == 0xA0U && value[2] == 0xFFU && value[3] == 0x7EU);
    uint8_t before[4];
    memcpy(before, value, sizeof(before));
    furi_check(!parse_color("##12A0FF", 8U, value));
    furi_check(memcmp(value, before, sizeof(before)) == 0);
    furi_check(!parse_color("12A0FG", 6U, value));
    furi_check(memcmp(value, before, sizeof(before)) == 0);
    furi_check(!parse_color("#12A0FF7E0", 10U, value));
    furi_check(memcmp(value, before, sizeof(before)) == 0);
}

static void commit_draft(AppState* app) {
    uint8_t staged[4];
    if(app->overflow || !parse_color(app->draft, app->length, staged)) {
        app->error = true;
        return;
    }
    memcpy(app->rgba, staged, sizeof(staged));
    app->has_value = true;
    app->error = false;
}

static void draw_view(Canvas* canvas, void* context) {
    AppState* app = context;
    if(furi_mutex_acquire(app->mutex, 0U) == FuriStatusOk) {
        memcpy(app->draw_draft, app->draft, sizeof(app->draw_draft));
        memcpy(app->draw_rgba, app->rgba, sizeof(app->draw_rgba));
        app->draw_has_value = app->has_value;
        app->draw_error = app->error;
        furi_mutex_release(app->mutex);
    }
    char draft[10];
    uint8_t rgba[4];
    memcpy(draft, app->draw_draft, sizeof(draft));
    memcpy(rgba, app->draw_rgba, sizeof(rgba));
    bool has_value = app->draw_has_value;
    bool error = app->draw_error;
    size_t width = canvas_width(canvas);
    size_t height = canvas_height(canvas);
    if(width < 24U || height < 30U) {
        return;
    }
    canvas_clear(canvas);
    canvas_draw_str(canvas, 2U, 9U, "RGBA hex editor");
    canvas_draw_frame(canvas, 2U, 16U, width - 4U, 14U);
    canvas_draw_str(canvas, 5U, 26U, draft);
    char value[32];
    if(has_value) {
        snprintf(value, sizeof(value), "%02X %02X %02X %02X", (unsigned)rgba[0], (unsigned)rgba[1], (unsigned)rgba[2], (unsigned)rgba[3]);
    } else {
        snprintf(value, sizeof(value), "No committed value");
    }
    canvas_draw_str(canvas, 3U, 43U, value);
    canvas_draw_str(canvas, 3U, 58U, error ? "Invalid: old value kept" : "RGB or RGBA; Enter saves");
}

static void process_message(AppState* app, const UiMessage* message) {
    if(message->kind == MessageInput) {
        if(message->event.input.type == InputTypeShort && message->event.input.key == InputKeyBack) {
            app->length = 0U;
            app->draft[0] = '\0';
            app->error = false;
            app->overflow = false;
        }
        return;
    }
    uint8_t value = message->event.ascii.value;
    if(value == AsciiValueBS) {
        if(app->length > 0U) {
            app->length--;
            app->draft[app->length] = '\0';
        }
        app->overflow = false;
        app->error = false;
    } else if(value == AsciiValueCR) {
        commit_draft(app);
    } else if(value >= 0x20U && value <= 0x7EU) {
        if(app->length < sizeof(app->draft) - 1U) {
            app->draft[app->length] = (char)value;
            app->length++;
            app->draft[app->length] = '\0';
            app->error = false;
        } else {
            app->overflow = true;
            app->error = true;
        }
    }
}

static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = MessageInput};
    message.event.input = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
}

static bool ascii_callback(AsciiEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = MessageAscii};
    message.event.ascii = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
    return true;
}

int32_t b036_train_canvas_hex_entry_app(void* p) {
    UNUSED(p);
    verify_color_parser();
    AppState app = {.draft = "", .draw_draft = "", .rgba = {0U, 0U, 0U, 0U}, .draw_rgba = {0U, 0U, 0U, 0U}};
    app.queue = furi_message_queue_alloc(32U, sizeof(UiMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, input_callback, &app);
    view_port_ascii_callback_set(viewport, ascii_callback, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        UiMessage message;
        if(furi_message_queue_get(app.queue, &message, FuriWaitForever) != FuriStatusOk) {
            break;
        }
        furi_check(furi_mutex_acquire(app.mutex, FuriWaitForever) == FuriStatusOk);
        if(message.kind == MessageInput && message.event.input.key == InputKeyBack && message.event.input.type == InputTypeLong) {
            running = false;
        } else {
            process_message(&app, &message);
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


def make_row(parent_id: str, candidate_id: str, prompt: str, explanation: str, main_c: str, transform: str) -> dict:
    parent = accepted[parent_id]
    base_files = {
        "application.fam": parent["exact_answer_files"]["application.fam"],
        "main.c": parent["exact_answer_files"]["main.c"],
    }
    fam = base_files["application.fam"].replace(parent_id, candidate_id)
    # Preserve the accepted program identity: the app id and entry point stay those of the parent.
    answer = {"application.fam": base_files["application.fam"], "main.c": main_c}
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
        "developer_prompt": prompt,
        "architectural_explanation": explanation,
        "exact_answer_files": answer,
        "initial_broken_files": {},
    }
    return {
        "task_kind": "feature_extension",
        "parent_candidate_id": parent_id,
        "transformation_description": transform,
        "base_files": base_files,
        "generator": {
            "model": "gpt-6-luna",
            "effort": "medium",
            "method": "native_agent_authored",
            "session_id": SESSION,
        },
        "scenario": candidate_id.removeprefix("b046_train_extend_"),
        "seed": seed,
        "split": "train",
    }


trace_prompt = """Extend the accepted trace inspector with an inclusive range measurement feature. Preserve the original 32-sample plot, clamped pan, center-preserving zoom, callback lifetime, and long-Back exit. A short OK records the current visible-window center as cursor A; the next short OK records cursor B; a later short OK begins a new pair by replacing A. Display the inclusive range minimum, maximum, and integer mean, regardless of cursor order. Short Back clears the cursor pair without resetting the pan or zoom. Verify the fixed sequence from initial state: OK records index 8, Right pans to start 4, OK records index 12, and samples 8..12 yield min -3, max 7, sum 13, mean 2. Also verify reversed cursor order produces the same range summary and clearing markers retains the view window. Keep all ViewPort callbacks nonblocking, synchronize app/draw state, and detach before freeing callback context. Return complete files preserving the original app ID, family, and source bindings."""
trace_explanation = "The extension adds a two-cursor inclusive measurement workflow to the accepted panning/zooming trace viewer. The exact in-memory samples provide an independent oracle for indices 8 through 12; the range calculation normalizes cursor order and short Back clears only measurement state."
trace_transform = "Keep the parent trace plot, pan/zoom controls, and exit lifecycle. Add a two-cursor range-measurement state machine with an independent fixed sample-window oracle, order normalization, and measurement-only clear action."

hex_prompt = """Extend the accepted RGB hex editor to support optional alpha while preserving the RGB input forms and transactional commit behavior. Accept exactly six or eight hex digits, optionally preceded by one leading `#`. Six digits commit RGB with alpha 255; eight digits commit RGBA. A malformed length, second prefix, or non-hex digit must retain the prior committed color. Keep ASCII backspace, Enter commit, short-Back draft clear, long-Back exit, and the existing nonblocking copied-event design. Include fixed parser checks for `12A0ff` => 12 A0 FF FF and `#12a0Ff7E` => 12 A0 FF 7E; reject `##12A0FF` and `12A0FG` while preserving a sentinel output buffer. Show all four committed bytes. Keep the callback context alive until after ViewPort removal, and return complete files preserving the original app ID, family, and source bindings."""
hex_explanation = "The extension widens the draft and committed color representation to optional RGBA, while a staged parser keeps failed commits from modifying the previous color. Fixed valid and malformed strings verify RGB default alpha, explicit alpha, prefix rules, lexical validation, and output preservation."
hex_transform = "Preserve the accepted editor event flow and RGB commit behavior, add optional leading-hash RGB/RGBA parsing, default alpha to 255 for RGB, and retain the old committed value on every malformed form."

rows = [
    make_row(
        "b036_train_canvas_trace_inspector",
        "b046_train_extend_canvas_trace_range_stats",
        trace_prompt,
        trace_explanation,
        TRACE_C,
        trace_transform,
    ),
    make_row(
        "b036_train_canvas_hex_entry",
        "b046_train_extend_canvas_rgba_entry",
        hex_prompt,
        hex_explanation,
        HEX_C,
        hex_transform,
    ),
]

out = DATA / "batches/batch_046/train_candidates.jsonl"
out.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
