#include <furi.h>
#include <gui/gui.h>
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
    if(!app || !event) {
        return 0;
    }
    if(event->type == InputTypeShort) {
        if(event->key == InputKeyUp) {
            if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
                if(app->value < GAUGE_MAX) {
                    app->value += GAUGE_STEP;
                    if(app->value > GAUGE_MAX) {
                        app->value = GAUGE_MAX;
                    }
                    view_port_update(app->viewport);
                }
                furi_mutex_release(app->mutex);
            }
        } else if(event->key == InputKeyDown) {
            if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
                if(app->value > GAUGE_MIN) {
                    app->value -= GAUGE_STEP;
                    if(app->value < GAUGE_MIN) {
                        app->value = GAUGE_MIN;
                    }
                    view_port_update(app->viewport);
                }
                furi_mutex_release(app->mutex);
            }
        } else if(event->key == InputKeyBack) {
            return 1;
        }
    } else if(event->type == InputTypeLong) {
        if(event->key == InputKeyOk) {
            if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) == FuriStatusOk) {
                if(app->value != GAUGE_DEFAULT) {
                    app->value = GAUGE_DEFAULT;
                    view_port_update(app->viewport);
                }
                furi_mutex_release(app->mutex);
            }
        }
    }
    return 0;
}

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    if(!app || !canvas) {
        return;
    }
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

    canvas_draw_frame(canvas, 10, 40, 108, 20);
    size_t bar_width = (size_t)((int32_t)snapshot * 104 / GAUGE_MAX);
    if(bar_width > 0) {
        canvas_draw_box(canvas, 12, 42, bar_width, 16);
    }
}

static void gauge_input_callback(InputEvent* event, void* context) {
    GaugeApp* app = context;
    if(!app || !event) {
        return;
    }
    /* Zero timeout: drop the event if the queue is full. */
    furi_message_queue_put(app->queue, event, 0);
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
    view_port_update(app.viewport);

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
    view_port_free(app.viewport);
    furi_message_queue_free(app.queue);
    furi_mutex_free(app.mutex);
    furi_record_close(RECORD_GUI);

    return 0;
}
