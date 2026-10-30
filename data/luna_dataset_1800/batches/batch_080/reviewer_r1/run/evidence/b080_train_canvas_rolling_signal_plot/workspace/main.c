#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define HISTORY_CAPACITY 12U
#define FIXTURE_COUNT 18U

typedef struct {
    int8_t channel_a;
    int8_t channel_b;
} Sample;

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    Sample history[HISTORY_CAPACITY];
    uint8_t head;
    uint8_t count;
    uint8_t next_fixture;
    uint8_t scale_index;
    bool show_channel_b;
} PlotApp;

typedef struct {
    InputEvent event;
} PlotMessage;

static const Sample fixture[FIXTURE_COUNT] = {
    {0, 5}, {3, 4}, {6, 2}, {8, -1}, {7, -4}, {4, -6},
    {0, -5}, {-4, -2}, {-7, 2}, {-8, 5}, {-5, 7}, {-1, 6},
    {3, 3}, {6, -1}, {5, -5}, {1, -7}, {-4, -3}, {-6, 2},
};
static const int8_t scales[] = {10, 20, 40};

static void viewport_input(InputEvent* event, void* context) {
    PlotApp* app = context;
    PlotMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}

static void append_sample(PlotApp* app, Sample sample) {
    app->history[app->head] = sample;
    app->head = (uint8_t)((app->head + 1U) % HISTORY_CAPACITY);
    if(app->count < HISTORY_CAPACITY) app->count++;
}

static void process_input(PlotApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;

    switch(event->key) {
    case InputKeyOk:
        if(app->next_fixture < FIXTURE_COUNT) {
            append_sample(app, fixture[app->next_fixture]);
            app->next_fixture++;
        }
        break;
    case InputKeyUp:
        if(app->scale_index + 1U < (sizeof(scales) / sizeof(scales[0]))) app->scale_index++;
        break;
    case InputKeyDown:
        if(app->scale_index > 0U) app->scale_index--;
        break;
    case InputKeyLeft:
    case InputKeyRight:
        app->show_channel_b = !app->show_channel_b;
        break;
    case InputKeyBack:
        app->head = 0U;
        app->count = 0U;
        app->next_fixture = 0U;
        memset(app->history, 0, sizeof(app->history));
        break;
    default:
        break;
    }
}

static void draw_view(Canvas* canvas, void* context) {
    PlotApp* app = context;
    Sample samples[HISTORY_CAPACITY];
    uint8_t count;
    uint8_t next_fixture;
    uint8_t scale_index;
    uint8_t head;
    bool show_channel_b;

    furi_check(furi_mutex_acquire(app->mutex, FuriWaitForever) == FuriStatusOk);
    memcpy(samples, app->history, sizeof(samples));
    count = app->count;
    next_fixture = app->next_fixture;
    scale_index = app->scale_index;
    head = app->head;
    show_channel_b = app->show_channel_b;
    furi_check(furi_mutex_release(app->mutex) == FuriStatusOk);

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "%c %u/%u  +/- %d", show_channel_b ? 'B' : 'A',
             (unsigned)next_fixture, (unsigned)FIXTURE_COUNT, (int)scales[scale_index]);
    canvas_draw_str(canvas, 2, 9, text);

    const int16_t left = 5;
    const int16_t right = 123;
    const int16_t top = 19;
    const int16_t bottom = 56;
    const int16_t mid = (int16_t)((top + bottom) / 2);
    canvas_draw_line(canvas, left, top, left, bottom);
    canvas_draw_line(canvas, left, mid, right, mid);
    canvas_draw_line(canvas, left, bottom, right, bottom);

    uint8_t first = (uint8_t)((head + HISTORY_CAPACITY - count) % HISTORY_CAPACITY);
    int16_t previous_x = 0;
    int16_t previous_y = 0;
    for(uint8_t i = 0U; i < count; i++) {
        uint8_t index = (uint8_t)((first + i) % HISTORY_CAPACITY);
        int8_t value = show_channel_b ? samples[index].channel_b : samples[index].channel_a;
        int16_t x = (int16_t)(left + 2 + (int16_t)i * 9);
        int16_t y = (int16_t)(mid - ((int16_t)value * (mid - top)) / scales[scale_index]);
        if(y < top) y = top;
        if(y > bottom) y = bottom;
        if(i > 0U) canvas_draw_line(canvas, previous_x, previous_y, x, y);
        canvas_draw_dot(canvas, x, y);
        previous_x = x;
        previous_y = y;
    }
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 2, 63, "OK sample  arrows view/scale  Back clear");
}

int32_t b080_train_canvas_rolling_signal_plot_app(void* p) {
    UNUSED(p);
    PlotApp app = {.scale_index = 1U};
    app.queue = furi_message_queue_alloc(8U, sizeof(PlotMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        PlotMessage message;
        if(furi_message_queue_get(app.queue, &message, FuriWaitForever) != FuriStatusOk) break;
        furi_check(furi_mutex_acquire(app.mutex, FuriWaitForever) == FuriStatusOk);
        process_input(&app, &message.event, &running);
        furi_check(furi_mutex_release(app.mutex) == FuriStatusOk);
        if(running) view_port_update(viewport);
    }
    gui_remove_view_port(gui, viewport);
    view_port_free(viewport);
    furi_record_close(RECORD_GUI);
    furi_mutex_free(app.mutex);
    furi_message_queue_free(app.queue);
    return 0;
}
