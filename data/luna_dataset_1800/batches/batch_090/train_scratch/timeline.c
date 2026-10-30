#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define SEGMENT_CAPACITY 8U
#define TOTAL_DURATION 60U
typedef struct { uint8_t id; uint8_t duration; } Segment;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    Segment segments[SEGMENT_CAPACITY];
    Segment undo_segments[SEGMENT_CAPACITY];
    uint8_t count;
    uint8_t selected;
    uint8_t next_id;
    uint8_t undo_count;
    uint8_t undo_selected;
    uint8_t undo_next_id;
    bool undo_valid;
} TimelineApp;
typedef struct { InputEvent event; } TimelineMessage;
static void save_undo(TimelineApp* app) {
    memcpy(app->undo_segments, app->segments, sizeof(app->undo_segments));
    app->undo_count = app->count;
    app->undo_selected = app->selected;
    app->undo_next_id = app->next_id;
    app->undo_valid = true;
}
static void undo_last(TimelineApp* app) {
    if(!app->undo_valid) return;
    memcpy(app->segments, app->undo_segments, sizeof(app->segments));
    app->count = app->undo_count;
    app->selected = app->undo_selected;
    app->next_id = app->undo_next_id;
    app->undo_valid = false;
}
static uint16_t timeline_total(const Segment* segments, uint8_t count) {
    uint16_t total = 0U;
    for(uint8_t i = 0U; i < count; i++) total = (uint16_t)(total + segments[i].duration);
    return total;
}
static void split_selected(TimelineApp* app) {
    if(app->count >= SEGMENT_CAPACITY) return;
    Segment* selected = &app->segments[app->selected];
    if(selected->duration < 2U) return;
    save_undo(app);
    uint8_t first = (uint8_t)(selected->duration / 2U);
    uint8_t second = (uint8_t)(selected->duration - first);
    uint8_t insert_at = (uint8_t)(app->selected + 1U);
    for(uint8_t i = app->count; i > insert_at; i--) app->segments[i] = app->segments[i - 1U];
    app->segments[app->selected].duration = first;
    app->segments[insert_at] = (Segment){.id = app->next_id++, .duration = second};
    app->count++;
}
static void reorder_selected(TimelineApp* app, int8_t direction) {
    if(direction < 0) {
        if(app->selected == 0U) return;
        save_undo(app);
        Segment tmp = app->segments[app->selected - 1U];
        app->segments[app->selected - 1U] = app->segments[app->selected];
        app->segments[app->selected] = tmp;
        app->selected--;
    } else {
        if(app->selected + 1U >= app->count) return;
        save_undo(app);
        Segment tmp = app->segments[app->selected + 1U];
        app->segments[app->selected + 1U] = app->segments[app->selected];
        app->segments[app->selected] = tmp;
        app->selected++;
    }
}
static void merge_selected(TimelineApp* app) {
    if(app->count <= 1U) return;
    save_undo(app);
    if(app->selected + 1U < app->count) {
        app->segments[app->selected].duration = (uint8_t)(app->segments[app->selected].duration + app->segments[app->selected + 1U].duration);
        for(uint8_t i = app->selected + 1U; i + 1U < app->count; i++) app->segments[i] = app->segments[i + 1U];
        app->count--;
    } else {
        uint8_t previous = (uint8_t)(app->selected - 1U);
        app->segments[previous].duration = (uint8_t)(app->segments[previous].duration + app->segments[app->selected].duration);
        app->selected = previous;
        app->count--;
    }
}
static void viewport_input(InputEvent* event, void* context) {
    TimelineApp* app = context;
    TimelineMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(TimelineApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->key == InputKeyOk && event->type == InputTypeLong) {
        undo_last(app);
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp:
        if(app->selected > 0U) app->selected--;
        break;
    case InputKeyDown:
        if(app->selected + 1U < app->count) app->selected++;
        break;
    case InputKeyLeft:
        reorder_selected(app, -1);
        break;
    case InputKeyRight:
        reorder_selected(app, 1);
        break;
    case InputKeyOk:
        split_selected(app);
        break;
    case InputKeyBack:
        merge_selected(app);
        break;
    default:
        break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    TimelineApp* app = context;
    Segment segments[SEGMENT_CAPACITY];
    uint8_t count, selected;
    bool undo_valid;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    memcpy(segments, app->segments, sizeof(segments));
    count = app->count;
    selected = app->selected;
    undo_valid = app->undo_valid;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    uint16_t total = timeline_total(segments, count);
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "Timeline %u/%u U:%u", (unsigned)total, (unsigned)TOTAL_DURATION, undo_valid ? 1U : 0U);
    canvas_draw_str(canvas, 2, 9, text);
    snprintf(text, sizeof(text), "Segment %u ID%u duration %u", (unsigned)(selected + 1U),
             (unsigned)segments[selected].id, (unsigned)segments[selected].duration);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 2, 19, text);
    const int16_t left = 4;
    int16_t x = left;
    for(uint8_t i = 0U; i < count; i++) {
        int16_t width = (int16_t)((uint16_t)segments[i].duration * 116U / total);
        if(width < 1) width = 1;
        canvas_draw_frame(canvas, x, 27, width, 17);
        if(i == selected) canvas_draw_box(canvas, x + 1, 29, width > 2 ? width - 2 : 1, 2);
        x = (int16_t)(x + width);
    }
    canvas_draw_str(canvas, 2, 55, "Up/Down select  Left/Right reorder");
    canvas_draw_str(canvas, 2, 63, "OK split Back merge HoldOK undo");
}
int32_t b090_train_canvas_timeline_segment_editor_app(void* p) {
    UNUSED(p);
    TimelineApp app = {.segments={{1U,10U},{2U,20U},{3U,30U}},.count=3U,.next_id=4U};
    app.queue = furi_message_queue_alloc(8U, sizeof(TimelineMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        TimelineMessage message;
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
