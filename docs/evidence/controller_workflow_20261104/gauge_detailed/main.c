#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <gui/canvas.h>
#include <input/input.h>

#define GAUGE_MIN 0
#define GAUGE_MAX 100
#define GAUGE_STEP 5
#define GAUGE_DEFAULT 50
#define GAUGE_QUEUE_SIZE 8

typedef struct {
    int value;
    FuriMutex* mutex;
    ViewPort* viewport;
    FuriMessageQueue* queue;
} GaugeApp;

static int gauge_process_event(GaugeApp* app, const InputEvent* event) {
    if(!app || !event) return 0;

    if(event->type == InputTypeShort && event->key == InputKeyBack) return 1;

    const bool up = event->type == InputTypeShort && event->key == InputKeyUp;
    const bool down = event->type == InputTypeShort && event->key == InputKeyDown;
    const bool reset = event->type == InputTypeLong && event->key == InputKeyOk;

    if(!up && !down && !reset) return 0;

    if(furi_mutex_acquire(app->mutex, FuriWaitForever) != FuriStatusOk) return 0;

    const int before = app->value;
    int next = before;
    if(up) next += GAUGE_STEP;
    if(down) next -= GAUGE_STEP;
    if(reset) next = GAUGE_DEFAULT;
    if(next < GAUGE_MIN) next = GAUGE_MIN;
    if(next > GAUGE_MAX) next = GAUGE_MAX;

    app->value = next;
    furi_mutex_release(app->mutex);

    if(next != before) view_port_update(app->viewport);
    return 0;
}

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    if(!app || !canvas) return;

    if(furi_mutex_acquire(app->mutex, FuriWaitForever) != FuriStatusOk) return;
    const int snapshot = app->value;
    furi_mutex_release(app->mutex);

    char text[16];
    snprintf(text, sizeof(text), "%d", snapshot);
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str_aligned(canvas, 32, 20, AlignCenter, AlignCenter, text);
    canvas_draw_frame(canvas, 10, 40, 44, 10);
    const size_t bar_width = (size_t)((int32_t)snapshot * 42 / GAUGE_MAX);
    if(bar_width > 0) canvas_draw_box(canvas, 11, 41, bar_width, 8);
}

static void gauge_input_callback(InputEvent* event, void* context) {
    GaugeApp* app = context;
    if(!app || !event) return;
    furi_message_queue_put(app->queue, event, 0);
}

int32_t gui_gauge_app(void* context) {
    UNUSED(context);
    GaugeApp app;
    app.value = GAUGE_DEFAULT;
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    app.queue = furi_message_queue_alloc(GAUGE_QUEUE_SIZE, sizeof(InputEvent));
    app.viewport = view_port_alloc();
    view_port_draw_callback_set(app.viewport, gauge_draw, &app);
    view_port_input_callback_set(app.viewport, gauge_input_callback, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, app.viewport, GuiLayerFullscreen);
    InputEvent event;
    while(true) {
        if(furi_message_queue_get(app.queue, &event, FuriWaitForever) != FuriStatusOk) break;
        if(gauge_process_event(&app, &event)) break;
    }
    gui_remove_view_port(gui, app.viewport);
    furi_record_close(RECORD_GUI);
    view_port_free(app.viewport);
    furi_message_queue_free(app.queue);
    furi_mutex_free(app.mutex);
    return 0;
}