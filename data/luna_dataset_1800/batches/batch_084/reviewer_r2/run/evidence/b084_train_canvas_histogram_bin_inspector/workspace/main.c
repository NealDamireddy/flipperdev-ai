#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define VALUE_COUNT 24U
#define FINE_BINS 8U
#define MIN_VALUE (-16)

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t selected_bin;
    uint8_t resolution_index;
    uint8_t watched_fine_bins;
} HistogramApp;
typedef struct { InputEvent event; } HistogramMessage;
static const int8_t values[VALUE_COUNT] = {
    -15, -12, -11, -8, -7, -6, -3, -2, -1, 0, 1, 2,
    3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15,
};
static const uint8_t widths[] = {4U, 8U, 16U};

static uint8_t bin_count(uint8_t width) {
    return (uint8_t)(32U / width);
}
static uint8_t count_values(uint8_t bin, uint8_t width) {
    int16_t low = (int16_t)(MIN_VALUE + (int16_t)bin * width);
    int16_t high = (int16_t)(low + width);
    uint8_t count = 0U;
    for(uint8_t i = 0U; i < VALUE_COUNT; i++) {
        if(values[i] >= low && values[i] < high) count++;
    }
    return count;
}
static uint8_t fine_mask_for_bin(uint8_t bin, uint8_t width) {
    uint8_t fine_per_bin = (uint8_t)(width / 4U);
    uint8_t first = (uint8_t)(bin * fine_per_bin);
    uint8_t mask = 0U;
    for(uint8_t i = 0U; i < fine_per_bin; i++) mask |= (uint8_t)(1U << (first + i));
    return mask;
}
static void viewport_input(InputEvent* event, void* context) {
    HistogramApp* app = context;
    HistogramMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(HistogramApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    uint8_t width = widths[app->resolution_index];
    switch(event->key) {
    case InputKeyLeft:
        if(app->selected_bin > 0U) app->selected_bin--;
        break;
    case InputKeyRight:
        if(app->selected_bin + 1U < bin_count(width)) app->selected_bin++;
        break;
    case InputKeyUp:
    case InputKeyDown: {
        int16_t old_low = (int16_t)(MIN_VALUE + (int16_t)app->selected_bin * width);
        uint8_t next_index = app->resolution_index;
        if(event->key == InputKeyUp && next_index < 2U) next_index++;
        if(event->key == InputKeyDown && next_index > 0U) next_index--;
        uint8_t new_width = widths[next_index];
        int16_t anchored = (int16_t)(old_low - MIN_VALUE);
        app->selected_bin = (uint8_t)(anchored / new_width);
        app->resolution_index = next_index;
        break;
    }
    case InputKeyOk: {
        uint8_t mask = fine_mask_for_bin(app->selected_bin, width);
        if((app->watched_fine_bins & mask) == mask) {
            app->watched_fine_bins &= (uint8_t)~mask;
        } else {
            app->watched_fine_bins |= mask;
        }
        break;
    }
    case InputKeyBack:
        app->watched_fine_bins = 0U;
        break;
    default:
        break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    HistogramApp* app = context;
    uint8_t selected;
    uint8_t resolution;
    uint8_t watched;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    selected = app->selected_bin;
    resolution = app->resolution_index;
    watched = app->watched_fine_bins;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    uint8_t width = widths[resolution];
    uint8_t bins = bin_count(width);
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    int16_t low = (int16_t)(MIN_VALUE + (int16_t)selected * width);
    char text[32];
    snprintf(text, sizeof(text), "[%d,%d) n=%u", (int)low, (int)(low + width), (unsigned)count_values(selected, width));
    canvas_draw_str(canvas, 2, 9, text);

    const int16_t base_y = 52;
    const int16_t max_height = 30;
    for(uint8_t i = 0U; i < bins; i++) {
        uint8_t count = count_values(i, width);
        int16_t height = (int16_t)(count * max_height / 8U);
        int16_t x = (int16_t)(4 + (int16_t)i * 15);
        uint8_t fine_mask = fine_mask_for_bin(i, width);
        if(i == selected) canvas_draw_frame(canvas, x - 1, 17, 13, 39);
        if((watched & fine_mask) != 0U) canvas_draw_box(canvas, x + 4, 13, 4, 3);
        if(height > 0) canvas_draw_box(canvas, x + 2, base_y - height, 9, height);
        canvas_draw_line(canvas, x, base_y, x + 12, base_y);
    }
    canvas_set_font(canvas, FontSecondary);
    snprintf(text, sizeof(text), "width %u  OK watch  Back clear", (unsigned)width);
    canvas_draw_str(canvas, 2, 63, text);
}
int32_t b084_train_canvas_histogram_inspector_app(void* p) {
    UNUSED(p);
    HistogramApp app = {0};
    app.queue = furi_message_queue_alloc(8U, sizeof(HistogramMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        HistogramMessage message;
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
