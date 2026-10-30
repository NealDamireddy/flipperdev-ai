#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define ITEM_CAPACITY 10U
#define VISIBLE_ROWS 5U

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint16_t ids[ITEM_CAPACITY];
    uint16_t next_id;
    uint8_t count;
    uint8_t selected;
    uint8_t first_visible;
} VirtualListApp;
typedef struct { InputEvent event; } ListMessage;

static void keep_selection_visible(VirtualListApp* app) {
    if(app->selected < app->first_visible) app->first_visible = app->selected;
    if(app->selected >= app->first_visible + VISIBLE_ROWS) {
        app->first_visible = (uint8_t)(app->selected - VISIBLE_ROWS + 1U);
    }
    uint8_t max_first = app->count > VISIBLE_ROWS ? (uint8_t)(app->count - VISIBLE_ROWS) : 0U;
    if(app->first_visible > max_first) app->first_visible = max_first;
}
static void insert_after_selection(VirtualListApp* app) {
    if(app->count >= ITEM_CAPACITY) return;
    uint8_t insert_at = (uint8_t)(app->selected + 1U);
    for(uint8_t i = app->count; i > insert_at; i--) app->ids[i] = app->ids[i - 1U];
    app->ids[insert_at] = app->next_id++;
    app->count++;
    keep_selection_visible(app);
}
static void delete_selection(VirtualListApp* app) {
    if(app->count <= 1U) return;
    for(uint8_t i = app->selected; i + 1U < app->count; i++) app->ids[i] = app->ids[i + 1U];
    app->count--;
    if(app->selected >= app->count) app->selected = (uint8_t)(app->count - 1U);
    keep_selection_visible(app);
}
static void viewport_input(InputEvent* event, void* context) {
    VirtualListApp* app = context;
    ListMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(VirtualListApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp:
        if(app->selected > 0U) app->selected--;
        keep_selection_visible(app);
        break;
    case InputKeyDown:
        if(app->selected + 1U < app->count) app->selected++;
        keep_selection_visible(app);
        break;
    case InputKeyOk:
        insert_after_selection(app);
        break;
    case InputKeyBack:
        delete_selection(app);
        break;
    default:
        break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    VirtualListApp* app = context;
    uint16_t ids[ITEM_CAPACITY];
    uint8_t count;
    uint8_t selected;
    uint8_t first;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    memcpy(ids, app->ids, sizeof(ids));
    count = app->count;
    selected = app->selected;
    first = app->first_visible;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "Items %u  selected ID %u", (unsigned)count, (unsigned)ids[selected]);
    canvas_draw_str(canvas, 2, 9, text);
    canvas_set_font(canvas, FontSecondary);
    for(uint8_t row = 0U; row < VISIBLE_ROWS && first + row < count; row++) {
        uint8_t index = (uint8_t)(first + row);
        int16_t y = (int16_t)(20 + (int16_t)row * 8);
        snprintf(text, sizeof(text), "ID %u", (unsigned)ids[index]);
        if(index == selected) canvas_draw_frame(canvas, 1, y - 7, 62, 8);
        canvas_draw_str(canvas, 4, y, text);
    }
    canvas_draw_str(canvas, 2, 63, "OK insert after  Back delete  Hold exit");
}
int32_t b086_train_canvas_virtual_list_mutations_app(void* p) {
    UNUSED(p);
    VirtualListApp app = {.ids = {10U, 20U, 30U, 40U}, .next_id = 41U, .count = 4U};
    app.queue = furi_message_queue_alloc(8U, sizeof(ListMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        ListMessage message;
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
