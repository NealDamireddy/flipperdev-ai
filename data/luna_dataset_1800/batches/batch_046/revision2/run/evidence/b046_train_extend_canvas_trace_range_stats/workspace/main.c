#include <furi.h>
#include <inttypes.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <stdint.h>

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t start;
    uint8_t span;
    uint8_t draw_start;
    uint8_t draw_span;
    uint8_t cursor_a;
    uint8_t cursor_b;
    uint8_t draw_cursor_a;
    uint8_t draw_cursor_b;
    uint8_t cursor_count;
    uint8_t draw_cursor_count;
} AppState;

static const int8_t samples[32] = {
    0, 2, 5, 3, -1, -4, -2, 1, 6, 7, 3, 0, -3, -6, -2, 2,
    4, 1, -1, -5, -7, -3, 1, 5, 6, 2, -2, -4, 0, 3, 7, 4,
};

static bool trace_stats(uint8_t first, uint8_t last, int8_t* minimum, int8_t* maximum, int32_t* sum) {
    if(first > last || last >= 32U || minimum == NULL || maximum == NULL || sum == NULL) {
        return false;
    }
    int8_t low = samples[first];
    int8_t high = samples[first];
    int32_t total = 0;
    for(uint8_t i = first; i <= last; i++) {
        if(samples[i] < low) {
            low = samples[i];
        }
        if(samples[i] > high) {
            high = samples[i];
        }
        total += samples[i];
    }
    *minimum = low;
    *maximum = high;
    *sum = total;
    return true;
}

static bool trace_measure(uint8_t cursor_a, uint8_t cursor_b, int8_t* minimum, int8_t* maximum, int32_t* sum) {
    uint8_t first = cursor_a < cursor_b ? cursor_a : cursor_b;
    uint8_t last = cursor_a < cursor_b ? cursor_b : cursor_a;
    return trace_stats(first, last, minimum, maximum, sum);
}

static void clear_cursors(AppState* app) {
    app->cursor_count = 0U;
}

static void verify_known_window(void) {
    int8_t minimum = 0;
    int8_t maximum = 0;
    int32_t sum = 0;
    furi_check(trace_measure(8U, 12U, &minimum, &maximum, &sum));
    furi_check(minimum == -3);
    furi_check(maximum == 7);
    furi_check(sum == 13);
    AppState state = {.start = 4U, .span = 16U, .cursor_a = 8U, .cursor_b = 12U, .cursor_count = 2U};
    clear_cursors(&state);
    furi_check(state.cursor_count == 0U && state.start == 4U && state.span == 16U);
    furi_check(sum / 5 == 2);
    furi_check(trace_measure(12U, 8U, &minimum, &maximum, &sum));
    furi_check(minimum == -3);
    furi_check(maximum == 7);
    furi_check(sum == 13);
}

static void draw_view(Canvas* canvas, void* context) {
    AppState* app = context;
    if(furi_mutex_acquire(app->mutex, 0U) == FuriStatusOk) {
        app->draw_start = app->start;
        app->draw_span = app->span;
        app->draw_cursor_a = app->cursor_a;
        app->draw_cursor_b = app->cursor_b;
        app->draw_cursor_count = app->cursor_count;
        furi_mutex_release(app->mutex);
    }
    uint8_t start = app->draw_start;
    uint8_t span = app->draw_span;
    uint8_t cursor_a = app->draw_cursor_a;
    uint8_t cursor_b = app->draw_cursor_b;
    uint8_t cursor_count = app->draw_cursor_count;
    size_t width = canvas_width(canvas);
    size_t height = canvas_height(canvas);
    if(width < 16U || height < 38U) {
        return;
    }
    canvas_clear(canvas);
    char label[24];
    snprintf(label, sizeof(label), "Trace %u..%u", (unsigned)start, (unsigned)(start + span - 1U));
    canvas_draw_str(canvas, 2U, 8U, label);
    int32_t x0 = 4;
    int32_t y0 = 14;
    size_t plot_width = width - 8U;
    size_t plot_height = height - 32U;
    if(plot_width < 2U || plot_height < 2U) {
        return;
    }
    for(uint8_t i = 1U; i < span; i++) {
        int32_t x1 = x0 + (int32_t)((size_t)(i - 1U) * (plot_width - 1U) / (span - 1U));
        int32_t x2 = x0 + (int32_t)((size_t)i * (plot_width - 1U) / (span - 1U));
        int32_t y1 = y0 + (int32_t)((8 - samples[start + i - 1U]) * (int32_t)(plot_height - 1U) / 16);
        int32_t y2 = y0 + (int32_t)((8 - samples[start + i]) * (int32_t)(plot_height - 1U) / 16);
        canvas_draw_line(canvas, x1, y1, x2, y2);
    }
    if(cursor_count > 0U && cursor_a >= start && cursor_a < start + span) {
        int32_t x = x0 + (int32_t)((size_t)(cursor_a - start) * (plot_width - 1U) / (span - 1U));
        canvas_draw_line(canvas, x, y0, x, y0 + (int32_t)plot_height - 1);
    }
    if(cursor_count > 1U && cursor_b >= start && cursor_b < start + span) {
        int32_t x = x0 + (int32_t)((size_t)(cursor_b - start) * (plot_width - 1U) / (span - 1U));
        canvas_draw_line(canvas, x, y0, x, y0 + (int32_t)plot_height - 1);
    }
    if(cursor_count > 1U) {
        int8_t minimum = 0;
        int8_t maximum = 0;
        int32_t sum = 0;
        if(trace_measure(cursor_a, cursor_b, &minimum, &maximum, &sum)) {
            uint8_t first = cursor_a < cursor_b ? cursor_a : cursor_b;
            uint8_t last = cursor_a < cursor_b ? cursor_b : cursor_a;
            char stats[32];
            int32_t mean = sum / ((int32_t)last - first + 1);
            snprintf(stats, sizeof(stats), "%u-%u lo%d hi%d m%" PRId32, (unsigned)first, (unsigned)last, minimum, maximum, mean);
            canvas_draw_str(canvas, 2U, height - 2U, stats);
        }
    } else {
        canvas_draw_str(canvas, 2U, height - 2U, "OK: mark window center");
    }
}

static void process_input(AppState* app, const InputEvent* event) {
    if(event->type != InputTypeShort) {
        return;
    }
    uint8_t old_span = app->span;
    uint8_t center = (uint8_t)(app->start + app->span / 2U);
    if(event->key == InputKeyUp && app->span > 4U) {
        app->span /= 2U;
    } else if(event->key == InputKeyDown && app->span < 32U) {
        app->span *= 2U;
    } else if(event->key == InputKeyLeft) {
        uint8_t step = app->span / 4U;
        if(step == 0U) {
            step = 1U;
        }
        app->start = app->start > step ? (uint8_t)(app->start - step) : 0U;
    } else if(event->key == InputKeyRight) {
        uint8_t step = app->span / 4U;
        if(step == 0U) {
            step = 1U;
        }
        uint8_t max_start = (uint8_t)(32U - app->span);
        app->start = app->start + step > max_start ? max_start : (uint8_t)(app->start + step);
    } else if(event->key == InputKeyOk) {
        uint8_t marked = (uint8_t)(app->start + app->span / 2U);
        if(app->cursor_count == 0U || app->cursor_count >= 2U) {
            app->cursor_a = marked;
            app->cursor_count = 1U;
        } else {
            app->cursor_b = marked;
            app->cursor_count = 2U;
        }
    }
    if(app->span != old_span) {
        app->start = center > app->span / 2U ? (uint8_t)(center - app->span / 2U) : 0U;
        uint8_t max_start = (uint8_t)(32U - app->span);
        if(app->start > max_start) {
            app->start = max_start;
        }
    }
    if(event->key == InputKeyBack) {
        clear_cursors(app);
    }
}

static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    (void)furi_message_queue_put(app->queue, event, 0U);
}

int32_t b036_train_canvas_trace_inspector_app(void* p) {
    UNUSED(p);
    verify_known_window();
    AppState app = {.start = 0U, .span = 16U};
    app.queue = furi_message_queue_alloc(16U, sizeof(InputEvent));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    furi_check(app.queue != NULL && app.mutex != NULL);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, input_callback, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        InputEvent event;
        if(furi_message_queue_get(app.queue, &event, FuriWaitForever) != FuriStatusOk) {
            break;
        }
        furi_check(furi_mutex_acquire(app.mutex, FuriWaitForever) == FuriStatusOk);
        if(event.key == InputKeyBack && event.type == InputTypeLong) {
            running = false;
        } else {
            process_input(&app, &event);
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
