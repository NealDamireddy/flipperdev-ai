#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <stdint.h>

typedef enum {
    UiMessageInput,
    UiMessageAscii,
} UiMessageKind;

typedef struct {
    UiMessageKind kind;
    union {
        InputEvent input;
        AsciiEvent ascii;
    } event;
} UiMessage;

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
    UiMessage message = {.kind = UiMessageInput};
    message.event.input = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
}

static bool ascii_callback(AsciiEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = UiMessageAscii};
    message.event.ascii = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
    return true;
}

int32_t b036_train_canvas_scroll_sections_app(void* p) {
    UNUSED(p);
    verify_model_contract();
    AppState app = {
        .model = {.selected = 0U, .first = 0U, .visible = 5U, .saved = 0U},
        .last_snapshot = {.selected = 0U, .first = 0U, .saved = 0U},
    };
    app.queue = furi_message_queue_alloc(32U, sizeof(UiMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_height(viewport, 64U);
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
        if(message.kind == UiMessageInput && message.event.input.key == InputKeyBack && message.event.input.type == InputTypeLong) {
            running = false;
        } else if(message.kind == UiMessageInput) {
            apply_event(&app.model, &message.event.input);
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
