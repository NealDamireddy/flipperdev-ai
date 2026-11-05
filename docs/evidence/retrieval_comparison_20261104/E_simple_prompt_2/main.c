#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>

#define GAUGE_MIN 0
#define GAUGE_MAX 100
#define GAUGE_STEP 5
#define GAUGE_DEFAULT 50
#define GAUGE_MUTEX_TIMEOUT 100

typedef struct {
    int value;
    FuriMutex* mutex;
    ViewPort* viewport;
} GaugeApp;

static int gauge_process_event(GaugeApp* app, const InputEvent* event) {
    if(!app || !event) {
        return 0;
    }
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
        return 0;
    }
    int changed = 0;
    if(event->type == InputTypeShort) {
        if(event->key == InputKeyUp) {
            if(app->value < GAUGE_MAX) {
                app->value += GAUGE_STEP;
                changed = 1;
            }
        } else if(event->key == InputKeyDown) {
            if(app->value > GAUGE_MIN) {
                app->value -= GAUGE_STEP;
                changed = 1;
            }
        }
    } else if(event->type == InputTypeLong && event->key == InputKeyOk) {
        if(app->value != GAUGE_DEFAULT) {
            app->value = GAUGE_DEFAULT;
            changed = 1;
        }
    }
    furi_mutex_release(app->mutex);
    if(changed && app->viewport) {
        view_port_update(app->viewport);
    }
    if(event->type == InputTypeShort && event->key == InputKeyBack) {
        return 1;
    }
    return 0;
}

static void gauge_draw(Canvas* canvas, void* context) {
    GaugeApp* app = context;
    if(!app || !canvas) {
        return;
    }
    if(furi_mutex_acquire(app->mutex, GAUGE_MUTEX_TIMEOUT) != FuriStatusOk) {
        return;
    }
    int value = app->value;
    furi_mutex_release(app->mutex);

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[16];
    snprintf(text, sizeof(text), "%d", value);
    canvas_draw_str_aligned(canvas, 64, 20, AlignCenter, AlignCenter, text);

    const int bar_x = 10;
    const int bar_y = 40;
    const int bar_w = 108;
    const int bar_h = 12;
    canvas_draw_frame(canvas, bar_x, bar_y, bar_w, bar_h);
    int fill = (value * (bar_w - 2)) / GAUGE_MAX;
    if(fill > 0) {
        canvas_draw_box(canvas, bar_x + 1, bar_y + 1, fill, bar_h - 2);
    }
}

int32_t gauge_app(void* context) {
    UNUSED(context);
    GaugeApp app;
    app.value = GAUGE_DEFAULT;
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    app.viewport = view_port_alloc();
    view_port_draw_callback_set(app.viewport, gauge_draw, &app);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, app.viewport, GuiLayerFullscreen);

    FuriMessageQueue* queue = furi_message_queue_alloc(8, sizeof(InputEvent));
    view_port_input_callback_set(app.viewport, NULL, NULL);

    int running = 1;
    while(running) {
        InputEvent event;
        if(furi_message_queue_get(queue, &event, 100) == FuriStatusOk) {
            running = !gauge_process_event(&app, &event);
        }
    }

    view_port_input_callback_set(app.viewport, NULL, NULL);
    gui_remove_view_port(gui, app.viewport);
    furi_record_close(RECORD_GUI);
    furi_message_queue_free(queue);
    view_port_free(app.viewport);
    furi_mutex_free(app.mutex);
    return 0;
}
