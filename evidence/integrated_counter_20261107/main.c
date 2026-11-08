#include <furi.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>

#define COUNTER_MAX 8
#define CELL_COUNT 8
#define CELL_X0 4
#define CELL_Y 35
#define CELL_W 10
#define CELL_H 10
#define CELL_STEP 15

typedef struct {
    Gui* gui;
    ViewPort* view_port;
    FuriMutex* mutex;
    uint8_t count;
    bool exit_requested;
} CounterApp;

static void counter_draw(Canvas* canvas, void* context) {
    CounterApp* app = context;
    uint8_t count;

    furi_mutex_acquire(app->mutex, FuriWaitForever);
    count = app->count;
    furi_mutex_release(app->mutex);

    canvas_set_color(canvas, ColorWhite);
    canvas_clear(canvas);
    canvas_set_color(canvas, ColorBlack);

    char text[16];
    snprintf(text, sizeof(text), "Count: %u", (unsigned)count);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 4, 20, text);

    for(uint8_t i = 0; i < CELL_COUNT; i++) {
        int32_t x = CELL_X0 + CELL_STEP * i;
        if(i < count) {
            canvas_draw_box(canvas, x, CELL_Y, CELL_W, CELL_H);
        } else {
            canvas_draw_frame(canvas, x, CELL_Y, CELL_W, CELL_H);
        }
    }
}

static void counter_input(InputEvent* event, void* context) {
    CounterApp* app = context;

    if(event->type != InputTypeShort) {
        return;
    }

    if(event->key == InputKeyOk) {
        furi_mutex_acquire(app->mutex, FuriWaitForever);
        if(app->count < COUNTER_MAX) {
            app->count++;
        }
        furi_mutex_release(app->mutex);
        view_port_update(app->view_port);
    } else if(event->key == InputKeyBack) {
        furi_mutex_acquire(app->mutex, FuriWaitForever);
        app->exit_requested = true;
        furi_mutex_release(app->mutex);
    }
    /* InputKeyUp: leave the screen unchanged. Other keys ignored. */
}

int32_t integration_counter_app(void* context) {
    UNUSED(context);

    CounterApp* app = malloc(sizeof(CounterApp));
    if(!app) {
        return -1;
    }
    app->gui = NULL;
    app->view_port = NULL;
    app->mutex = NULL;
    app->count = 0;
    app->exit_requested = false;

    app->gui = furi_record_open(RECORD_GUI);
    if(!app->gui) {
        free(app);
        return -1;
    }
    app->mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    if(!app->mutex) {
        furi_record_close(RECORD_GUI);
        free(app);
        return -1;
    }
    app->view_port = view_port_alloc();
    if(!app->view_port) {
        furi_mutex_free(app->mutex);
        furi_record_close(RECORD_GUI);
        free(app);
        return -1;
    }

    view_port_draw_callback_set(app->view_port, counter_draw, app);
    view_port_input_callback_set(app->view_port, counter_input, app);
    gui_add_view_port(app->gui, app->view_port, GuiLayerFullscreen);

    while(true) {
        furi_mutex_acquire(app->mutex, FuriWaitForever);
        bool exit = app->exit_requested;
        furi_mutex_release(app->mutex);
        if(exit) {
            break;
        }
        furi_delay_ms(10);
    }

    gui_remove_view_port(app->gui, app->view_port);
    view_port_free(app->view_port);
    furi_record_close(RECORD_GUI);
    furi_mutex_free(app->mutex);
    free(app);
    return 0;
}