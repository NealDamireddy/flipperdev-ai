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
#define GAUGE_MUTEX_TIMEOUT FuriWaitForever

typedef struct {
    int value;
    FuriMutex* mutex;
    ViewPort* viewport;
    FuriMessageQueue* queue;
} GaugeApp;

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    char text[16];

    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
        // Failed to acquire: leave value unchanged and do not release.
        return;
    }
    const int value = app->value;
    snprintf(text, sizeof(text), "%d", value);
    furi_mutex_release(app->mutex);

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_frame(canvas, 0, 0, 128, 64);
    canvas_draw_str_aligned(canvas, 64, 20, AlignCenter, AlignCenter, "Gauge");
    canvas_draw_str_aligned(canvas, 64, 40, AlignCenter, AlignCenter, text);
    // Gauge bar: filled portion proportional to value.
    canvas_draw_box(canvas, 10, 52, (size_t)((108 * value) / GAUGE_MAX), 4);
}

static void gauge_input(InputEvent* event, void* context) {
    GaugeApp* app = context;
    // Zero timeout on a full queue: drop the event rather than block.
    furi_message_queue_put(app->queue, event, 0);
}

static int gauge_process_event(GaugeApp* app, const InputEvent* event) {
    if(event->type == InputTypeShort) {
        switch(event->key) {
        case InputKeyUp:
            if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
                return 0;
            }
            if(app->value < GAUGE_MAX) {
                app->value += GAUGE_STEP;
                if(app->value > GAUGE_MAX) {
                    app->value = GAUGE_MAX;
                }
            }
            furi_mutex_release(app->mutex);
            view_port_update(app->viewport);
            break;
        case InputKeyDown:
            if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
                return 0;
            }
            if(app->value > GAUGE_MIN) {
                app->value -= GAUGE_STEP;
                if(app->value < GAUGE_MIN) {
                    app->value = GAUGE_MIN;
                }
            }
            furi_mutex_release(app->mutex);
            view_port_update(app->viewport);
            break;
        case InputKeyBack:
            return 1;
        case InputKeyOk:
            // Short OK does nothing.
            break;
        default:
            break;
        }
    } else if(event->type == InputTypeLong) {
        if(event->key == InputKeyOk) {
            if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
                return 0;
            }
            app->value = GAUGE_DEFAULT;
            furi_mutex_release(app->mutex);
            view_port_update(app->viewport);
        }
    }
    // Press/Release/Repeat and other keys are ignored.
    return 0;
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
    view_port_input_callback_set(app.viewport, gauge_input, &app);
    gui_add_view_port(gui, app.viewport, GuiLayerFullscreen);
    view_port_update(app.viewport);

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
    furi_record_close(RECORD_GUI);
    view_port_free(app.viewport);
    furi_message_queue_free(app.queue);
    furi_mutex_free(app.mutex);

    return 0;
}