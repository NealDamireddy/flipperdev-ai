#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define CURVE_POINTS 4U
typedef struct { uint8_t x; uint8_t y; } CurvePoint;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    CurvePoint points[CURVE_POINTS];
    uint8_t selected;
} CurveApp;
typedef struct { InputEvent event; } CurveMessage;

static uint8_t interpolate(const CurvePoint* points, uint8_t x) {
    if(x <= points[0].x) return points[0].y;
    if(x >= points[CURVE_POINTS - 1U].x) return points[CURVE_POINTS - 1U].y;
    for(uint8_t i = 0U; i + 1U < CURVE_POINTS; i++) {
        if(x <= points[i + 1U].x) {
            int16_t dx = (int16_t)(points[i + 1U].x - points[i].x);
            int16_t dy = (int16_t)points[i + 1U].y - points[i].y;
            int16_t offset = (int16_t)(x - points[i].x);
            int16_t value = (int16_t)(points[i].y + (offset * dy) / dx);
            return (uint8_t)value;
        }
    }
    return points[CURVE_POINTS - 1U].y;
}
static void viewport_input(InputEvent* event, void* context) {
    CurveApp* app = context;
    CurveMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(CurveApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    CurvePoint* point = &app->points[app->selected];
    switch(event->key) {
    case InputKeyLeft: {
        uint8_t minimum = app->selected == 0U ? 0U : (uint8_t)(app->points[app->selected - 1U].x + 5U);
        point->x = point->x >= (uint8_t)(minimum + 5U) ? (uint8_t)(point->x - 5U) : minimum;
        break;
    }
    case InputKeyRight: {
        uint8_t maximum = app->selected + 1U == CURVE_POINTS ? 100U : (uint8_t)(app->points[app->selected + 1U].x - 5U);
        point->x = point->x <= (uint8_t)(maximum - 5U) ? (uint8_t)(point->x + 5U) : maximum;
        break;
    }
    case InputKeyUp:
        if(point->y <= 95U) point->y = (uint8_t)(point->y + 5U);
        break;
    case InputKeyDown:
        if(point->y >= 5U) point->y = (uint8_t)(point->y - 5U);
        break;
    case InputKeyOk:
        app->selected = (uint8_t)((app->selected + 1U) % CURVE_POINTS);
        break;
    case InputKeyBack:
        app->points[0] = (CurvePoint){10U,20U};
        app->points[1] = (CurvePoint){35U,45U};
        app->points[2] = (CurvePoint){65U,55U};
        app->points[3] = (CurvePoint){90U,80U};
        app->selected = 0U;
        break;
    default:
        break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    CurveApp* app = context;
    CurvePoint points[CURVE_POINTS];
    uint8_t selected;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    memcpy(points, app->points, sizeof(points));
    selected = app->selected;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[48];
    snprintf(text, sizeof(text), "Curve point %u/4 (%u,%u)", (unsigned)selected,
             (unsigned)points[selected].x, (unsigned)points[selected].y);
    canvas_draw_str(canvas, 2, 9, text);
    const int16_t left = 6;
    const int16_t top = 16;
    const int16_t width = 112;
    const int16_t height = 28;
    canvas_draw_frame(canvas, left, top, width, height);
    int16_t previous_x = left + ((uint16_t)points[0].x * (uint16_t)(width - 2)) / 100U;
    int16_t previous_y = top + height - 2 - ((uint16_t)points[0].y * (uint16_t)(height - 4)) / 100U;
    canvas_draw_line(canvas, left, previous_y, previous_x, previous_y);
    for(uint8_t i = 0U; i < CURVE_POINTS; i++) {
        int16_t x = left + ((uint16_t)points[i].x * (uint16_t)(width - 2)) / 100U;
        int16_t y = top + height - 2 - ((uint16_t)points[i].y * (uint16_t)(height - 4)) / 100U;
        if(i > 0U) canvas_draw_line(canvas, previous_x, previous_y, x, y);
        canvas_draw_box(canvas, x - 1, y - 1, 3, 3);
        if(i == selected) canvas_draw_frame(canvas, x - 3, y - 3, 7, 7);
        previous_x = x;
        previous_y = y;
    }
    int16_t end_y = top + height - 2 - ((uint16_t)points[CURVE_POINTS - 1U].y * (uint16_t)(height - 4)) / 100U;
    canvas_draw_line(canvas, previous_x, end_y, left + width - 2, end_y);
    canvas_set_font(canvas, FontSecondary);
    snprintf(text, sizeof(text), "y(0,20,50,80,100)=%u,%u,%u,%u,%u",
             (unsigned)interpolate(points, 0U), (unsigned)interpolate(points, 20U),
             (unsigned)interpolate(points, 50U), (unsigned)interpolate(points, 80U),
             (unsigned)interpolate(points, 100U));
    canvas_draw_str(canvas, 2, 53, text);
    canvas_draw_str(canvas, 2, 63, "Arrows edit  OK next  Back reset");
}
int32_t b088_train_canvas_calibration_curve_editor_app(void* p) {
    UNUSED(p);
    CurveApp app = {.points = {{10U,20U},{35U,45U},{65U,55U},{90U,80U}}};
    app.queue = furi_message_queue_alloc(8U, sizeof(CurveMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        CurveMessage message;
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
