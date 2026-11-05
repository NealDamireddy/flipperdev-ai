#include <furi.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <input/input.h>

#define GAUGE_STEP 5
#define GAUGE_MIN 0
#define GAUGE_MAX 100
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
    if(!app || !event) {
        return 0;
    }
    if(event->type != InputTypeShort && event->type != InputTypeLong) {
        return 0;
    }
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
        return 0;
    }
    bool changed = false;
    switch(event->key) {
    case InputKeyUp:
        if(event->type == InputTypeShort) {
            if(app->value < GAUGE_MAX) {
                app->value += GAUGE_STEP;
                if(app->value > GAUGE_MAX) {
                    app->value = GAUGE_MAX;
                }
                changed = true;
            }
        }
        break;
    case InputKeyDown:
        if(event->type == InputTypeShort) {
            if(app->value > GAUGE_MIN) {
                app->value -= GAUGE_STEP;
                if(app->value < GAUGE_MIN) {
                    app->value = GAUGE_MIN;
                }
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
    if(changed && app->viewport) {
        view_port_update(app->viewport);
    }
    furi_mutex_release(app->mutex);
    return 0;
}

static void gauge_input_callback(InputEvent* event, void* context) {
    GaugeApp* app = context;
    if(!app || !event) {
        return;
    }
    furi_message_queue_put(app->queue, event, 0);
}

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    if(!app || !canvas) {
        return;
    }
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
        return;
    }
    int snapshot = app->value;
    furi_mutex_release(app->mutex);

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[16];
    snprintf(text, sizeof(text), "%d", snapshot);
    canvas_draw_str_aligned(canvas, 64, 20, AlignCenter, AlignCenter, text);

    canvas_draw_frame(canvas, 10, 40, 108, 20);
    int bar_width = (snapshot * 104) / GAUGE_MAX;
    if(bar_width > 0) {
        canvas_draw_box(canvas, 12, 42, (size_t)bar_width, 16);
    }
}

int32_t gui_gauge_app(void* context) {
    UNUSED(context);
    GaugeApp app;
    app.value = GAUGE_DEFAULT;
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    app.queue = furi_message_queue_alloc(GAUGE_QUEUE_SIZE, sizeof(InputEvent));
    app.viewport = view_port_alloc();

    Gui* gui = furi_record_open(RECORD_GUI);
    view_port_draw_callback_set(app.viewport, gauge_draw, &app);
    view_port_input_callback_set(app.viewport, gauge_input_callback, &app);
    gui_add_view_port(gui, app.viewport, GuiLayerFullscreen);

    bool running = true;
    while(running) {
        InputEvent event;
        if(furi_message_queue_get(app.queue, &event, FuriWaitForever) == FuriStatusOk) {
            if(gauge_process_event(&app, &event)) {
                running = false;
            }
        }
    }

    gui_remove_view_port(gui, app.viewport);
    furi_record_close(RECORD_GUI);
    view_port_free(app.viewport);
    furi_message_queue_free(app.queue);
    furi_mutex_free(app.mutex);
    return 0;
}