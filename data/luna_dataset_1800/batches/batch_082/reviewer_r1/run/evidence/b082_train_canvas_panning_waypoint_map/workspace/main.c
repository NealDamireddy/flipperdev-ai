#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define MAP_WIDTH 16U
#define MAP_HEIGHT 12U
#define VIEW_COLUMNS 8U
#define VIEW_ROWS 5U

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint16_t waypoints[MAP_HEIGHT];
    uint8_t cursor_x;
    uint8_t cursor_y;
    uint8_t origin_x;
    uint8_t origin_y;
    bool blocked_attempt;
} MapApp;

typedef struct {
    InputEvent event;
} MapMessage;

static const uint16_t blocked_rows[MAP_HEIGHT] = {
    0x0000U, 0x0200U, 0x0200U, 0x0270U, 0x0010U, 0x0010U,
    0x0710U, 0x0010U, 0x0010U, 0x00E0U, 0x0080U, 0x0000U,
};

static bool cell_is_blocked(uint8_t x, uint8_t y) {
    return (blocked_rows[y] & (uint16_t)(1U << x)) != 0U;
}

static uint8_t waypoint_count(const uint16_t* rows) {
    uint8_t count = 0U;
    for(uint8_t y = 0U; y < MAP_HEIGHT; y++) {
        uint16_t bits = rows[y];
        for(uint8_t x = 0U; x < MAP_WIDTH; x++) {
            if((bits & (uint16_t)(1U << x)) != 0U) count++;
        }
    }
    return count;
}

static void keep_cursor_visible(MapApp* app) {
    if(app->cursor_x < app->origin_x) app->origin_x = app->cursor_x;
    if(app->cursor_x >= app->origin_x + VIEW_COLUMNS) {
        app->origin_x = (uint8_t)(app->cursor_x - VIEW_COLUMNS + 1U);
    }
    if(app->cursor_y < app->origin_y) app->origin_y = app->cursor_y;
    if(app->cursor_y >= app->origin_y + VIEW_ROWS) {
        app->origin_y = (uint8_t)(app->cursor_y - VIEW_ROWS + 1U);
    }
}

static void viewport_input(InputEvent* event, void* context) {
    MapApp* app = context;
    MapMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}

static void process_input(MapApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;

    app->blocked_attempt = false;
    switch(event->key) {
    case InputKeyUp:
        if(app->cursor_y > 0U) app->cursor_y--;
        break;
    case InputKeyDown:
        if(app->cursor_y + 1U < MAP_HEIGHT) app->cursor_y++;
        break;
    case InputKeyLeft:
        if(app->cursor_x > 0U) app->cursor_x--;
        break;
    case InputKeyRight:
        if(app->cursor_x + 1U < MAP_WIDTH) app->cursor_x++;
        break;
    case InputKeyOk: {
        uint16_t mask = (uint16_t)(1U << app->cursor_x);
        if(cell_is_blocked(app->cursor_x, app->cursor_y)) {
            app->blocked_attempt = true;
        } else {
            app->waypoints[app->cursor_y] ^= mask;
        }
        break;
    }
    case InputKeyBack: {
        uint16_t mask = (uint16_t)(1U << app->cursor_x);
        app->waypoints[app->cursor_y] &= (uint16_t)~mask;
        break;
    }
    default:
        break;
    }
    keep_cursor_visible(app);
}

static void draw_view(Canvas* canvas, void* context) {
    MapApp* app = context;
    uint16_t waypoints[MAP_HEIGHT];
    uint8_t cursor_x;
    uint8_t cursor_y;
    uint8_t origin_x;
    uint8_t origin_y;
    bool blocked_attempt;

    furi_check(furi_mutex_acquire(app->mutex, FuriWaitForever) == FuriStatusOk);
    memcpy(waypoints, app->waypoints, sizeof(waypoints));
    cursor_x = app->cursor_x;
    cursor_y = app->cursor_y;
    origin_x = app->origin_x;
    origin_y = app->origin_y;
    blocked_attempt = app->blocked_attempt;
    furi_check(furi_mutex_release(app->mutex) == FuriStatusOk);

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "Map %u,%u  view %u,%u",
             (unsigned)cursor_x, (unsigned)cursor_y,
             (unsigned)origin_x, (unsigned)origin_y);
    canvas_draw_str(canvas, 1, 8, text);

    const int16_t cell_w = 15;
    const int16_t cell_h = 8;
    const int16_t left = 3;
    const int16_t top = 12;
    for(uint8_t row = 0U; row < VIEW_ROWS; row++) {
        for(uint8_t col = 0U; col < VIEW_COLUMNS; col++) {
            uint8_t x = (uint8_t)(origin_x + col);
            uint8_t y = (uint8_t)(origin_y + row);
            int16_t px = (int16_t)(left + (int16_t)col * cell_w);
            int16_t py = (int16_t)(top + (int16_t)row * cell_h);
            canvas_draw_frame(canvas, px, py, cell_w - 1, cell_h - 1);
            if(cell_is_blocked(x, y)) {
                canvas_draw_line(canvas, px + 3, py + 2, px + cell_w - 4, py + cell_h - 3);
                canvas_draw_line(canvas, px + cell_w - 4, py + 2, px + 3, py + cell_h - 3);
            } else if((waypoints[y] & (uint16_t)(1U << x)) != 0U) {
                canvas_draw_box(canvas, px + 5, py + 2, 4, 4);
            }
            if(x == cursor_x && y == cursor_y) {
                canvas_draw_frame(canvas, px + 1, py + 1, cell_w - 3, cell_h - 3);
            }
        }
    }
    canvas_set_font(canvas, FontSecondary);
    snprintf(text, sizeof(text), "%u marks  %s",
             (unsigned)waypoint_count(waypoints), blocked_attempt ? "blocked" : "OK set Back erase");
    canvas_draw_str(canvas, 1, 62, text);
}

int32_t b082_train_canvas_panning_waypoint_map_app(void* p) {
    UNUSED(p);
    MapApp app = {0};
    app.queue = furi_message_queue_alloc(8U, sizeof(MapMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);

    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        MapMessage message;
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
