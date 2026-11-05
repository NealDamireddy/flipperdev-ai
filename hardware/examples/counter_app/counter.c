#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <stdio.h>

typedef struct {
    FuriMutex* mutex;
    FuriMessageQueue* queue;
    unsigned count;
} Counter;

static void draw(Canvas* canvas, void* ctx) {
    Counter* state = ctx;
    furi_mutex_acquire(state->mutex, FuriWaitForever);
    unsigned count = state->count;
    furi_mutex_release(state->mutex);
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 12, "Hardware Verify");
    char text[24];
    snprintf(text, sizeof(text), "Count: %u", count);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 2, 27, text);
    // Independent screen assertions count filled cells in this fixed region.
    for(unsigned i = 0; i < 8; ++i) {
        if(i < count) canvas_draw_box(canvas, 4 + i * 15, 35, 10, 10);
        else canvas_draw_frame(canvas, 4 + i * 15, 35, 10, 10);
    }
    canvas_draw_str(canvas, 2, 60, "OK +1 (max 8), Back exits");
}

static void input(InputEvent* event, void* ctx) {
    Counter* state = ctx;
    furi_message_queue_put(state->queue, event, 0);
}

int32_t hw_verify_counter_app(void* arg) {
    UNUSED(arg);
    Counter state = {.mutex = furi_mutex_alloc(FuriMutexTypeNormal),
                     .queue = furi_message_queue_alloc(16, sizeof(InputEvent)), .count = 0};
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewPort* viewport = view_port_alloc();
    view_port_draw_callback_set(viewport, draw, &state);
    view_port_input_callback_set(viewport, input, &state);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    FURI_LOG_I("HwVerify", "counter_started");
    bool running = true;
    while(running) {
        InputEvent event;
        if(furi_message_queue_get(state.queue, &event, FuriWaitForever) != FuriStatusOk) continue;
        if(event.type != InputTypeShort) continue;
        if(event.key == InputKeyBack) running = false;
        else if(event.key == InputKeyOk) {
            furi_mutex_acquire(state.mutex, FuriWaitForever);
            if(state.count < 8) ++state.count;
            unsigned count = state.count;
            furi_mutex_release(state.mutex);
            FURI_LOG_I("HwVerify", "count=%u", count);
            view_port_update(viewport);
        }
    }
    view_port_enabled_set(viewport, false);
    gui_remove_view_port(gui, viewport);
    view_port_free(viewport);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(state.queue);
    furi_mutex_free(state.mutex);
    FURI_LOG_I("HwVerify", "counter_stopped");
    return 0;
}
