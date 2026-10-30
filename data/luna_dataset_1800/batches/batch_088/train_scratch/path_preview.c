#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define MAP_WIDTH 10U
#define MAP_HEIGHT 8U
#define CELL_COUNT (MAP_WIDTH * MAP_HEIGHT)

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t goal_x;
    uint8_t goal_y;
    uint16_t route_rows[MAP_HEIGHT];
    uint8_t distance;
    bool route_valid;
} PathApp;
typedef struct { InputEvent event; } PathMessage;
static const uint16_t walls[MAP_HEIGHT] = {
    0x0000U, 0x0020U, 0x0020U, 0x00E0U, 0x0080U, 0x0000U, 0x001CU, 0x0010U,
};
static bool is_wall(uint8_t x, uint8_t y) {
    return (walls[y] & (uint16_t)(1U << x)) != 0U;
}
static bool shortest_path(uint8_t goal_x, uint8_t goal_y, uint16_t* route, uint8_t* distance) {
    int16_t parent[CELL_COUNT];
    uint8_t levels[CELL_COUNT];
    uint8_t queue[CELL_COUNT];
    for(uint8_t i = 0U; i < CELL_COUNT; i++) {
        parent[i] = -1;
        levels[i] = 0U;
    }
    memset(route, 0, MAP_HEIGHT * sizeof(*route));
    if(is_wall(0U, 0U) || is_wall(goal_x, goal_y)) return false;

    uint8_t start = 0U;
    uint8_t goal = (uint8_t)(goal_y * MAP_WIDTH + goal_x);
    uint8_t head = 0U;
    uint8_t tail = 0U;
    queue[tail++] = start;
    parent[start] = start;
    while(head < tail && parent[goal] < 0) {
        uint8_t current = queue[head++];
        uint8_t x = (uint8_t)(current % MAP_WIDTH);
        uint8_t y = (uint8_t)(current / MAP_WIDTH);
        uint8_t nx[4] = {x, x, x, x};
        uint8_t ny[4] = {y, y, y, y};
        bool valid[4] = {false, false, false, false};
        if(y > 0U) { ny[0] = (uint8_t)(y - 1U); valid[0] = true; }
        if(y + 1U < MAP_HEIGHT) { ny[1] = (uint8_t)(y + 1U); valid[1] = true; }
        if(x > 0U) { nx[2] = (uint8_t)(x - 1U); valid[2] = true; }
        if(x + 1U < MAP_WIDTH) { nx[3] = (uint8_t)(x + 1U); valid[3] = true; }
        for(uint8_t d = 0U; d < 4U; d++) {
            if(!valid[d] || is_wall(nx[d], ny[d])) continue;
            uint8_t next = (uint8_t)(ny[d] * MAP_WIDTH + nx[d]);
            if(parent[next] >= 0) continue;
            parent[next] = current;
            levels[next] = (uint8_t)(levels[current] + 1U);
            queue[tail++] = next;
        }
    }
    if(parent[goal] < 0) return false;
    *distance = levels[goal];
    uint8_t current = goal;
    while(true) {
        uint8_t x = (uint8_t)(current % MAP_WIDTH);
        uint8_t y = (uint8_t)(current / MAP_WIDTH);
        route[y] |= (uint16_t)(1U << x);
        if(current == start) break;
        current = (uint8_t)parent[current];
    }
    return true;
}
static void viewport_input(InputEvent* event, void* context) {
    PathApp* app = context;
    PathMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(PathApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp:
        if(app->goal_y > 0U) app->goal_y--;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyDown:
        if(app->goal_y + 1U < MAP_HEIGHT) app->goal_y++;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyLeft:
        if(app->goal_x > 0U) app->goal_x--;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyRight:
        if(app->goal_x + 1U < MAP_WIDTH) app->goal_x++;
        app->route_valid = false;
        memset(app->route_rows, 0, sizeof(app->route_rows));
        break;
    case InputKeyOk:
        app->route_valid = shortest_path(app->goal_x, app->goal_y, app->route_rows, &app->distance);
        break;
    case InputKeyBack:
        memset(app->route_rows, 0, sizeof(app->route_rows));
        app->route_valid = false;
        break;
    default: break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    PathApp* app = context;
    uint8_t goal_x, goal_y, distance;
    uint16_t route[MAP_HEIGHT];
    bool route_valid;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    goal_x = app->goal_x;
    goal_y = app->goal_y;
    memcpy(route, app->route_rows, sizeof(route));
    distance = app->distance;
    route_valid = app->route_valid;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    if(route_valid) snprintf(text, sizeof(text), "Goal %u,%u  %u steps", (unsigned)goal_x, (unsigned)goal_y, (unsigned)distance);
    else snprintf(text, sizeof(text), "Goal %u,%u  %s", (unsigned)goal_x, (unsigned)goal_y, is_wall(goal_x, goal_y) ? "blocked" : "press OK");
    canvas_draw_str(canvas, 2, 9, text);
    const int16_t left = 3;
    const int16_t top = 13;
    const int16_t cell_w = 12;
    const int16_t cell_h = 6;
    for(uint8_t y = 0U; y < MAP_HEIGHT; y++) {
        for(uint8_t x = 0U; x < MAP_WIDTH; x++) {
            int16_t px = (int16_t)(left + (int16_t)x * cell_w);
            int16_t py = (int16_t)(top + (int16_t)y * cell_h);
            if(is_wall(x, y)) {
                canvas_draw_line(canvas, px + 3, py + 1, px + 8, py + 4);
                canvas_draw_line(canvas, px + 8, py + 1, px + 3, py + 4);
            } else if((route[y] & (uint16_t)(1U << x)) != 0U) {
                canvas_draw_box(canvas, px + 5, py + 2, 2, 2);
            }
            if(x == 0U && y == 0U) canvas_draw_frame(canvas, px + 1, py, cell_w - 2, cell_h - 1);
            if(x == goal_x && y == goal_y) canvas_draw_frame(canvas, px, py, cell_w - 1, cell_h - 1);
        }
    }
}
int32_t b088_train_canvas_obstacle_path_preview_app(void* p) {
    UNUSED(p);
    PathApp app = {.goal_x = 9U, .goal_y = 7U};
    app.queue = furi_message_queue_alloc(8U, sizeof(PathMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        PathMessage message;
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
