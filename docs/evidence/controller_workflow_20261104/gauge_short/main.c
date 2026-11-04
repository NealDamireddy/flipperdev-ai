#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <gui/canvas.h>
#include <input/input.h>

#define GAUGE_STEP 5
#define GAUGE_MIN 0
#define GAUGE_MAX 100
#define GAUGE_DEFAULT 50
#define GAUGE_MUTEX_TIMEOUT 100

typedef struct {
    int value;
    FuriMutex* mutex;
    ViewPort* viewport;
    FuriMessageQueue* input_queue;
} GaugeApp;

static int gauge_process_event(GaugeApp* app, const InputEvent* event) {
    if(!app || !event) return 0;
    if(event->key == InputKeyBack && event->type == InputTypeShort) {
        return 1;
    }
    if(event->key == InputKeyUp && event->type == InputTypeShort) {
        if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
            if(app->value < GAUGE_MAX) {
                app->value += GAUGE_STEP;
                if(app->value > GAUGE_MAX) app->value = GAUGE_MAX;
            }
            furi_mutex_release(app->mutex);
            view_port_update(app->viewport);
        }
    } else if(event->key == InputKeyDown && event->type == InputTypeShort) {
        if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
            if(app->value > GAUGE_MIN) {
                app->value -= GAUGE_STEP;
                if(app->value < GAUGE_MIN) app->value = GAUGE_MIN;
            }
            furi_mutex_release(app->mutex);
            view_port_update(app->viewport);
        }
    } else if(event->key == InputKeyOk && event->type == InputTypeLong) {
        if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
            app->value = GAUGE_DEFAULT;
            furi_mutex_release(app->mutex);
            view_port_update(app->viewport);
        }
    }
    return 0;
}

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    if(!app || !canvas) return;
    int snapshot = 0;
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
        snapshot = app->value;
        furi_mutex_release(app->mutex);
    }
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[16];
    snprintf(text, sizeof(text), "%d", snapshot);
    canvas_draw_str_aligned(canvas, 64, 20, AlignCenter, AlignCenter, text);
    canvas_draw_frame(canvas, 10, 40, 108, 20);
    size_t bar_width = (size_t)((int)canvas_width(canvas) * snapshot / 100);
    if(bar_width > 0) {
        canvas_draw_box(canvas, 11, 41, bar_width, 18);
    }
}

static void gauge_input_callback(InputEvent* event, void* context) {
    GaugeApp* app = context;
    if(app && event) {
        furi_message_queue_put(app->input_queue, event, 0);
    }
}

int32_t gui_gauge_app(void* context) {
    UNUSED(context);
    GaugeApp app;
    app.value = GAUGE_DEFAULT;
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    app.viewport = view_port_alloc();
    app.input_queue = furi_message_queue_alloc(8, sizeof(InputEvent));

    view_port_draw_callback_set(app.viewport, gauge_draw, &app);
    view_port_input_callback_set(app.viewport, gauge_input_callback, &app);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, app.viewport, GuiLayerFullscreen);

    InputEvent event;
    while(true) {
        if(furi_message_queue_get(app.input_queue, &event, FuriWaitForever) == FuriStatusOk) {
            if(gauge_process_event(&app, &event)) {
                break;
            }
        }
    }

    gui_remove_view_port(gui, app.viewport);
    furi_record_close(RECORD_GUI);
    view_port_free(app.viewport);
    furi_message_queue_free(app.input_queue);
    furi_mutex_free(app.mutex);
    return 0;
}