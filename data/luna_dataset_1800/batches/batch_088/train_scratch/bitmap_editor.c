#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define BITMAP_SIDE 8U
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t bitmap[BITMAP_SIDE];
    uint8_t undo[BITMAP_SIDE];
    uint8_t cursor_x;
    uint8_t cursor_y;
    bool undo_valid;
} BitmapApp;
typedef struct { InputEvent event; } BitmapMessage;
static void save_undo(BitmapApp* app) {
    memcpy(app->undo, app->bitmap, sizeof(app->undo));
    app->undo_valid = true;
}
static void transform_bitmap(const uint8_t* source, uint8_t* destination, bool rotate) {
    memset(destination, 0, BITMAP_SIDE);
    for(uint8_t y = 0U; y < BITMAP_SIDE; y++) {
        for(uint8_t x = 0U; x < BITMAP_SIDE; x++) {
            if((source[y] & (uint8_t)(1U << x)) == 0U) continue;
            uint8_t out_x = rotate ? (uint8_t)(BITMAP_SIDE - 1U - y) : (uint8_t)(BITMAP_SIDE - 1U - x);
            uint8_t out_y = rotate ? x : y;
            destination[out_y] |= (uint8_t)(1U << out_x);
        }
    }
}
static void viewport_input(InputEvent* event, void* context) {
    BitmapApp* app = context;
    BitmapMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(BitmapApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type == InputTypeLong && event->key == InputKeyOk) {
        uint8_t transformed[BITMAP_SIDE];
        save_undo(app);
        transform_bitmap(app->bitmap, transformed, true);
        memcpy(app->bitmap, transformed, sizeof(app->bitmap));
        return;
    }
    if(event->type == InputTypeLong && event->key == InputKeyLeft) {
        uint8_t transformed[BITMAP_SIDE];
        save_undo(app);
        transform_bitmap(app->bitmap, transformed, false);
        memcpy(app->bitmap, transformed, sizeof(app->bitmap));
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp: if(app->cursor_y > 0U) app->cursor_y--; break;
    case InputKeyDown: if(app->cursor_y + 1U < BITMAP_SIDE) app->cursor_y++; break;
    case InputKeyLeft: if(app->cursor_x > 0U) app->cursor_x--; break;
    case InputKeyRight: if(app->cursor_x + 1U < BITMAP_SIDE) app->cursor_x++; break;
    case InputKeyOk:
        save_undo(app);
        app->bitmap[app->cursor_y] ^= (uint8_t)(1U << app->cursor_x);
        break;
    case InputKeyBack:
        if(app->undo_valid) {
            memcpy(app->bitmap, app->undo, sizeof(app->bitmap));
            app->undo_valid = false;
        }
        break;
    default: break;
    }
}
static void draw_view(Canvas* canvas, void* context) {
    BitmapApp* app = context;
    uint8_t bitmap[BITMAP_SIDE];
    uint8_t cursor_x, cursor_y;
    bool undo_valid;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    memcpy(bitmap, app->bitmap, sizeof(bitmap));
    cursor_x = app->cursor_x;
    cursor_y = app->cursor_y;
    undo_valid = app->undo_valid;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 9, undo_valid ? "Bitmap edit (undo ready)" : "Bitmap editor");
    const int16_t left = 4;
    const int16_t top = 14;
    const int16_t cell = 6;
    for(uint8_t y = 0U; y < BITMAP_SIDE; y++) {
        for(uint8_t x = 0U; x < BITMAP_SIDE; x++) {
            int16_t px = (int16_t)(left + (int16_t)x * cell);
            int16_t py = (int16_t)(top + (int16_t)y * cell);
            canvas_draw_frame(canvas, px, py, cell, cell);
            if((bitmap[y] & (uint8_t)(1U << x)) != 0U) canvas_draw_box(canvas, px + 1, py + 1, cell - 2, cell - 2);
            if(x == cursor_x && y == cursor_y) canvas_draw_frame(canvas, px, py, cell, cell);
        }
    }
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 56, 22, "OK pixel");
    canvas_draw_str(canvas, 56, 32, "hold OK rotate");
    canvas_draw_str(canvas, 56, 42, "hold Left flip");
    canvas_draw_str(canvas, 56, 52, "Back undo");
    canvas_draw_str(canvas, 2, 63, "Arrows select  Hold Back exits");
}
int32_t b088_train_canvas_bitmap_transform_undo_app(void* p) {
    UNUSED(p);
    BitmapApp app = {.bitmap = {0x18U,0x18U,0x18U,0x7EU,0xFFU,0x7EU,0x3CU,0x18U}};
    app.queue = furi_message_queue_alloc(8U, sizeof(BitmapMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        BitmapMessage message;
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
