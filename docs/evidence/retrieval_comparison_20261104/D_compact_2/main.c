#include <furi.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>

#define GAUGE_MIN 0
#define GAUGE_MAX 100
#define GAUGE_STEP 5
#define GAUGE_DEFAULT 50
#define GAUGE_QUEUE_SIZE 8
#define GAUGE_MUTEX_TIMEOUT 100

typedef struct {
    int value;
    FuriMutex* mutex;
    ViewPort* viewport;
    FuriMessageQueue* queue;
} GaugeApp;

static int gauge_process_event(GaugeApp* app, const InputEvent* event) {
    if(!event) return 0;
    if(event->type != InputTypeShort && event->type != InputTypeLong) return 0;

    bool changed = false;
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
        switch(event->key) {
        case InputKeyUp:
            if(event->type == InputTypeShort) {
                if(app->value < GAUGE_MAX) {
                    app->value += GAUGE_STEP;
                    if(app->value > GAUGE_MAX) app->value = GAUGE_MAX;
                    changed = true;
                }
            }
            break;
        case InputKeyDown:
            if(event->type == InputTypeShort) {
                if(app->value > GAUGE_MIN) {
                    app->value -= GAUGE_STEP;
                    if(app->value < GAUGE_MIN) app->value = GAUGE_MIN;
                    changed = true;
                }
            }
            break;
        case InputKeyOk:
            if(event->type == InputTypeLong) {
                if(app->value != GAUGE_DEFAULT) {
                    app->value = GAUGE_DEFAULT;
                    changed = true;
                }
            }
            break;
        case InputKeyBack:
            if(event->type == InputTypeShort) {
                furi_mutex_release(app->mutex);
                return 1;
            }
            break;
        default:
            break;
        }
        furi_mutex_release(app->mutex);
    }
    if(changed) view_port_update(app->viewport);
    return 0;
}

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    int snapshot = GAUGE_DEFAULT;
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
        snapshot = app->value;
        furi_mutex_release(app->mutex);
    }

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[16];
    snprintf(text, sizeof(text), "%d", snapshot);
    canvas_draw_str_aligned(canvas, 64, 20, AlignCenter, AlignCenter, text);

    const int bar_x = 10;
    const int bar_y = 40;
    const int bar_w = 108;
    const int bar_h = 12;
    canvas_draw_frame(canvas, bar_x, bar_y, bar_w, bar_h);
    int fill = (bar_w - 2) * snapshot / GAUGE_MAX;
    if(fill > 0) {
        canvas_draw_box(canvas, bar_x + 1, bar_y + 1, (size_t)fill, (size_t)(bar_h - 2));
    }
}

static void gauge_input_callback(InputEvent* event, void* context) {
    GaugeApp* app = context;
    if(furi_message_queue_put(app->queue, event, 0) != FuriStatusOk) {
        // queue full: drop event
    }
}

int32_t gui_gauge_app(void* context) {
    UNUSED(context);
    Gui* gui = furi_record_open(RECORD_GUI);

    GaugeApp app;
    app.value = GAUGE_DEFAULT;
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    app.queue = furi_message_queue_alloc(GAUGE_QUEUE_SIZE, sizeof(InputEvent));
    app.viewport = view_port_alloc();

    view_port_draw_callback_set(app.viewport, gauge_draw, &app);
    view_port_input_callback_set(app.viewport, gauge_input_callback, &app);
    gui_add_view_port(gui, app.viewport, GuiLayerFullscreen);

    bool running = true;
    while(running) {
        InputEvent event;
        if(furi_message_queue_get(app.queue, &event, FuriWaitForever) == FuriStatusOk) {
            if(gauge_process_event(&app, &event) == 1) {
                running = false;
            }
        }
    }

    gui_remove_view_port(gui, app.viewport);
    view_port_free(app.viewport);
    furi_message_queue_free(app.queue);
    furi_mutex_free(app.mutex);
    furi_record_close(RECORD_GUI);
    return 0;
}
