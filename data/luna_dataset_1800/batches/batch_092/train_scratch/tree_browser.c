#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define TREE_NODES 8U
#define NO_NODE 0xFFU
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint16_t expanded;
    uint8_t selected;
} TreeApp;
typedef struct { InputEvent event; } TreeMessage;
static const uint8_t parent_node[TREE_NODES] = {0U,0U,0U,1U,1U,0U,5U,5U};
static const uint8_t first_child[TREE_NODES] = {1U,3U,NO_NODE,NO_NODE,NO_NODE,6U,NO_NODE,NO_NODE};
static const uint8_t next_sibling[TREE_NODES] = {NO_NODE,2U,5U,4U,NO_NODE,NO_NODE,7U,NO_NODE};
static const char* node_names[TREE_NODES] = {"Root","Projects","Recent","Drafts","Saved","Tools","Calc","Search"};
static void append_visible(uint8_t node, uint16_t expanded, uint8_t* visible, uint8_t* count) {
    visible[(*count)++] = node;
    if((expanded & (uint16_t)(1U << node)) == 0U) return;
    uint8_t child = first_child[node];
    while(child != NO_NODE) {
        append_visible(child, expanded, visible, count);
        child = next_sibling[child];
    }
}
static uint8_t build_visible(uint16_t expanded, uint8_t* visible) {
    uint8_t count = 0U;
    append_visible(0U, expanded, visible, &count);
    return count;
}
static void move_visible(TreeApp* app, int8_t direction) {
    uint8_t visible[TREE_NODES];
    uint8_t count = build_visible(app->expanded, visible);
    uint8_t index = 0U;
    while(index < count && visible[index] != app->selected) index++;
    if(direction < 0 && index > 0U) app->selected = visible[index - 1U];
    if(direction > 0 && index + 1U < count) app->selected = visible[index + 1U];
}
static void collapse_nearest(TreeApp* app) {
    uint16_t selected_bit = (uint16_t)(1U << app->selected);
    if((app->expanded & selected_bit) != 0U) {
        app->expanded &= (uint16_t)~selected_bit;
        return;
    }
    if(app->selected == 0U) return;
    uint8_t ancestor = parent_node[app->selected];
    app->expanded &= (uint16_t)~(1U << ancestor);
    app->selected = ancestor;
}
static void process_input(TreeApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp: move_visible(app, -1); break;
    case InputKeyDown: move_visible(app, 1); break;
    case InputKeyRight:
        if(first_child[app->selected] != NO_NODE) app->expanded |= (uint16_t)(1U << app->selected);
        break;
    case InputKeyLeft:
    case InputKeyBack:
        collapse_nearest(app);
        break;
    default: break;
    }
}
static void viewport_input(InputEvent* event, void* context) {
    TreeApp* app = context;
    TreeMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void draw_view(Canvas* canvas, void* context) {
    TreeApp* app = context;
    uint16_t expanded;
    uint8_t selected;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    expanded = app->expanded;
    selected = app->selected;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;
    uint8_t visible[TREE_NODES];
    uint8_t count = build_visible(expanded, visible);

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 9, "Tree browser");
    canvas_set_font(canvas, FontSecondary);
    for(uint8_t row = 0U; row < count && row < 6U; row++) {
        uint8_t node = visible[row];
        uint8_t depth = 0U;
        uint8_t walk = node;
        while(walk != 0U && depth < TREE_NODES) { depth++; walk = parent_node[walk]; }
        int16_t y = (int16_t)(20 + (int16_t)row * 7);
        int16_t x = (int16_t)(2 + (int16_t)depth * 7);
        bool has_children = first_child[node] != NO_NODE;
        char text[28];
        snprintf(text, sizeof(text), "%c %s", has_children ? ((expanded & (1U << node)) ? '-' : '+') : ' ', node_names[node]);
        if(node == selected) canvas_draw_frame(canvas, 1, y - 6, 126, 7);
        canvas_draw_str(canvas, x, y, text);
    }
    canvas_draw_str(canvas, 2, 63, "Up/Down move Right open Left close");
}
int32_t b092_train_canvas_hierarchical_tree_browser_app(void* p) {
    UNUSED(p);
    TreeApp app = {.expanded = 1U, .selected = 0U};
    app.queue = furi_message_queue_alloc(8U, sizeof(TreeMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        TreeMessage message;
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
