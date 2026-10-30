#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define CHANNEL_COUNT 3U

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t page;
    uint8_t low[CHANNEL_COUNT];
    uint8_t high[CHANNEL_COUNT];
    bool focus_high[CHANNEL_COUNT];
} DashboardApp;
typedef struct { InputEvent event; } DashboardMessage;
static const char* channel_names[CHANNEL_COUNT] = {"Temp", "Pressure", "Voltage"};
static const uint8_t readings[CHANNEL_COUNT] = {42U, 56U, 37U};
static const uint8_t default_low[CHANNEL_COUNT] = {20U, 30U, 10U};
static const uint8_t default_high[CHANNEL_COUNT] = {70U, 80U, 60U};

static void viewport_input(InputEvent* event, void* context) {
    DashboardApp* app = context;
    DashboardMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void adjust_endpoint(DashboardApp* app, int8_t direction) {
    uint8_t page = app->page;
    if(app->focus_high[page]) {
        int16_t value = (int16_t)app->high[page] + (int16_t)direction * 5;
        int16_t minimum = (int16_t)app->low[page] + 5;
        if(value < minimum) value = minimum;
        if(value < 0) value = 0;
        if(value > 100) value = 100;
        app->high[page] = (uint8_t)value;
    } else {
        int16_t value = (int16_t)app->low[page] + (int16_t)direction * 5;
        int16_t maximum = (int16_t)app->high[page] - 5;
        if(value > maximum) value = maximum;
        if(value < 0) value = 0;
        if(value > 100) value = 100;
        app->low[page] = (uint8_t)value;
    }
}
static void process_input(DashboardApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyLeft:
        if(app->page > 0U) app->page--;
        break;
    case InputKeyRight:
        if(app->page + 1U < CHANNEL_COUNT) app->page++;
        break;
    case InputKeyUp:
        adjust_endpoint(app, 1);
        break;
    case InputKeyDown:
        adjust_endpoint(app, -1);
        break;
    case InputKeyOk:
        app->focus_high[app->page] = !app->focus_high[app->page];
        break;
    case InputKeyBack:
        app->low[app->page] = default_low[app->page];
        app->high[app->page] = default_high[app->page];
        app->focus_high[app->page] = false;
        break;
    default:
        break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    DashboardApp* app = context;
    uint8_t page;
    uint8_t lows[CHANNEL_COUNT];
    uint8_t highs[CHANNEL_COUNT];
    bool focus[CHANNEL_COUNT];
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    page = app->page;
    memcpy(lows, app->low, sizeof(lows));
    memcpy(highs, app->high, sizeof(highs));
    memcpy(focus, app->focus_high, sizeof(focus));
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "%s channel  %u/3", channel_names[page], (unsigned)(page + 1U));
    canvas_draw_str(canvas, 2, 9, text);
    canvas_set_font(canvas, FontSecondary);
    snprintf(text, sizeof(text), "Reading %u  band %u..%u", (unsigned)readings[page],
             (unsigned)lows[page], (unsigned)highs[page]);
    canvas_draw_str(canvas, 2, 22, text);
    const int16_t left = 8;
    const int16_t width = 112;
    int16_t low_x = (int16_t)(left + (uint16_t)lows[page] * (uint16_t)width / 100U);
    int16_t high_x = (int16_t)(left + (uint16_t)highs[page] * (uint16_t)width / 100U);
    int16_t reading_x = (int16_t)(left + (uint16_t)readings[page] * (uint16_t)width / 100U);
    canvas_draw_line(canvas, left, 39, left + width, 39);
    canvas_draw_line(canvas, low_x, 32, high_x, 32);
    canvas_draw_line(canvas, low_x, 29, low_x, 38);
    canvas_draw_line(canvas, high_x, 29, high_x, 38);
    canvas_draw_box(canvas, reading_x - 2, 37, 5, 5);
    int16_t focus_x = focus[page] ? high_x : low_x;
    canvas_draw_frame(canvas, focus_x - 3, 25, 7, 17);
    snprintf(text, sizeof(text), "Edit %s threshold", focus[page] ? "high" : "low");
    canvas_draw_str(canvas, 2, 53, text);
    canvas_draw_str(canvas, 2, 63, "Left/Right page  OK focus  Back reset");
}
int32_t b086_train_canvas_multichannel_threshold_dashboard_app(void* p) {
    UNUSED(p);
    DashboardApp app = {.low = {20U,30U,10U}, .high = {70U,80U,60U}};
    app.queue = furi_message_queue_alloc(8U, sizeof(DashboardMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        DashboardMessage message;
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
