#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define POINT_CAPACITY 8U
#define POINT_MINIMUM 3U

typedef struct { uint8_t x; uint8_t y; } Point;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    Point points[POINT_CAPACITY];
    uint8_t count;
    uint8_t selected;
} PolygonApp;
typedef struct { InputEvent event; } PolygonMessage;

static void viewport_input(InputEvent* event, void* context) {
    PolygonApp* app = context;
    PolygonMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void insert_midpoint(PolygonApp* app) {
    if(app->count >= POINT_CAPACITY) return;
    uint8_t next = (uint8_t)((app->selected + 1U) % app->count);
    Point midpoint = {
        .x = (uint8_t)((app->points[app->selected].x + app->points[next].x) / 2U),
        .y = (uint8_t)((app->points[app->selected].y + app->points[next].y) / 2U),
    };
    uint8_t insert_at = (uint8_t)(app->selected + 1U);
    for(uint8_t i = app->count; i > insert_at; i--) app->points[i] = app->points[i - 1U];
    app->points[insert_at] = midpoint;
    app->count++;
    app->selected = insert_at;
}
static void delete_selected(PolygonApp* app) {
    if(app->count <= POINT_MINIMUM) return;
    for(uint8_t i = app->selected; i + 1U < app->count; i++) app->points[i] = app->points[i + 1U];
    app->count--;
    if(app->selected >= app->count) app->selected = (uint8_t)(app->count - 1U);
}
static void process_input(PolygonApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->key == InputKeyOk && event->type == InputTypeLong) {
        insert_midpoint(app);
        return;
    }
    if(event->type != InputTypeShort) return;
    Point* point = &app->points[app->selected];
    switch(event->key) {
    case InputKeyLeft:
        point->x = point->x >= 5 ? (uint8_t)(point->x - 5U) : 0U;
        break;
    case InputKeyRight:
        point->x = point->x <= 95 ? (uint8_t)(point->x + 5U) : 100U;
        break;
    case InputKeyUp:
        point->y = point->y <= 95 ? (uint8_t)(point->y + 5U) : 100U;
        break;
    case InputKeyDown:
        point->y = point->y >= 5 ? (uint8_t)(point->y - 5U) : 0U;
        break;
    case InputKeyOk:
        app->selected = (uint8_t)((app->selected + 1U) % app->count);
        break;
    case InputKeyBack:
        delete_selected(app);
        break;
    default:
        break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    PolygonApp* app = context;
    Point points[POINT_CAPACITY];
    uint8_t count;
    uint8_t selected;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    memcpy(points, app->points, sizeof(points));
    count = app->count;
    selected = app->selected;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "Polygon %u/8 vertex %u", (unsigned)count, (unsigned)selected);
    canvas_draw_str(canvas, 2, 9, text);
    const int16_t left = 5;
    const int16_t top = 15;
    const int16_t width = 116;
    const int16_t height = 34;
    canvas_draw_frame(canvas, left, top, width, height);
    for(uint8_t i = 0U; i < count; i++) {
        uint8_t next = (uint8_t)((i + 1U) % count);
        int16_t x1 = (int16_t)(left + 2 + ((uint16_t)points[i].x * (uint16_t)(width - 4)) / 100U);
        int16_t y1 = (int16_t)(top + height - 2 - ((uint16_t)points[i].y * (uint16_t)(height - 4)) / 100U);
        int16_t x2 = (int16_t)(left + 2 + ((uint16_t)points[next].x * (uint16_t)(width - 4)) / 100U);
        int16_t y2 = (int16_t)(top + height - 2 - ((uint16_t)points[next].y * (uint16_t)(height - 4)) / 100U);
        canvas_draw_line(canvas, x1, y1, x2, y2);
        canvas_draw_box(canvas, x1 - 1, y1 - 1, 3, 3);
        if(i == selected) canvas_draw_frame(canvas, x1 - 2, y1 - 2, 5, 5);
    }
    canvas_set_font(canvas, FontSecondary);
    snprintf(text, sizeof(text), "P%u (%u,%u)  arrows move", (unsigned)selected,
             (unsigned)points[selected].x, (unsigned)points[selected].y);
    canvas_draw_str(canvas, 2, 56, text);
    canvas_draw_str(canvas, 2, 63, "OK select; long OK add; Back delete");
}
int32_t b086_train_canvas_bounded_polygon_editor_app(void* p) {
    UNUSED(p);
    PolygonApp app = {.points = {{10U,20U},{50U,20U},{30U,70U}}, .count = 3U};
    app.queue = furi_message_queue_alloc(8U, sizeof(PolygonMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        PolygonMessage message;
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
