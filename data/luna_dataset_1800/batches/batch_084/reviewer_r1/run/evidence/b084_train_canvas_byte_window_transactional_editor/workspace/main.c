#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define RECORD_BYTES 16U
#define VISIBLE_BYTES 6U

typedef enum { EditReady, EditCommitted, EditBadHeader, EditBadFlags } EditStatus;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t committed[RECORD_BYTES];
    uint8_t draft[RECORD_BYTES];
    uint8_t cursor_nibble;
    uint8_t first_visible;
    EditStatus status;
} ByteEditorApp;
typedef struct { InputEvent event; } ByteMessage;

static void update_window(ByteEditorApp* app) {
    uint8_t byte_index = (uint8_t)(app->cursor_nibble / 2U);
    if(byte_index < app->first_visible) app->first_visible = byte_index;
    if(byte_index >= app->first_visible + VISIBLE_BYTES) {
        app->first_visible = (uint8_t)(byte_index - VISIBLE_BYTES + 1U);
    }
}
static void edit_nibble(ByteEditorApp* app, int8_t delta) {
    uint8_t byte_index = (uint8_t)(app->cursor_nibble / 2U);
    uint8_t shift = (app->cursor_nibble & 1U) == 0U ? 4U : 0U;
    uint8_t nibble = (uint8_t)((app->draft[byte_index] >> shift) & 0x0FU);
    nibble = (uint8_t)((nibble + delta + 16) & 0x0F);
    app->draft[byte_index] = (uint8_t)((app->draft[byte_index] & (uint8_t)~(0x0FU << shift)) | (uint8_t)(nibble << shift));
    app->status = EditReady;
}
static void viewport_input(InputEvent* event, void* context) {
    ByteEditorApp* app = context;
    ByteMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void commit_draft(ByteEditorApp* app) {
    if(app->draft[0] != 0xA6U) {
        app->status = EditBadHeader;
    } else if((app->draft[6] & 0xF0U) != 0U) {
        app->status = EditBadFlags;
    } else {
        memcpy(app->committed, app->draft, sizeof(app->committed));
        app->status = EditCommitted;
    }
}
static void process_input(ByteEditorApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyLeft:
        if(app->cursor_nibble > 0U) app->cursor_nibble--;
        app->status = EditReady;
        break;
    case InputKeyRight:
        if(app->cursor_nibble + 1U < RECORD_BYTES * 2U) app->cursor_nibble++;
        app->status = EditReady;
        break;
    case InputKeyUp:
        edit_nibble(app, 1);
        break;
    case InputKeyDown:
        edit_nibble(app, -1);
        break;
    case InputKeyOk:
        commit_draft(app);
        break;
    case InputKeyBack:
        memcpy(app->draft, app->committed, sizeof(app->draft));
        app->status = EditReady;
        break;
    default:
        break;
    }
    update_window(app);
}
static const char* status_text(EditStatus status) {
    switch(status) {
    case EditCommitted: return "committed";
    case EditBadHeader: return "reject: header";
    case EditBadFlags: return "reject: reserved flags";
    default: return "draft";
    }
}
static void draw_view(Canvas* canvas, void* context) {
    ByteEditorApp* app = context;
    uint8_t committed[RECORD_BYTES];
    uint8_t draft[RECORD_BYTES];
    uint8_t cursor;
    uint8_t first;
    EditStatus status;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    memcpy(committed, app->committed, sizeof(committed));
    memcpy(draft, app->draft, sizeof(draft));
    cursor = app->cursor_nibble;
    first = app->first_visible;
    status = app->status;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    char text[32];
    snprintf(text, sizeof(text), "Record edit: %s", status_text(status));
    canvas_draw_str(canvas, 2, 9, text);
    canvas_set_font(canvas, FontSecondary);
    snprintf(text, sizeof(text), "Byte window %u..%u / 15", (unsigned)first, (unsigned)(first + VISIBLE_BYTES - 1U));
    canvas_draw_str(canvas, 2, 20, text);
    uint8_t cursor_byte = (uint8_t)(cursor / 2U);
    uint8_t cursor_col = (uint8_t)(cursor_byte - first);
    uint8_t cursor_nib = (uint8_t)(cursor & 1U);
    for(uint8_t col = 0U; col < VISIBLE_BYTES; col++) {
        uint8_t index = (uint8_t)(first + col);
        int16_t x = (int16_t)(5 + (int16_t)col * 20);
        snprintf(text, sizeof(text), "%02X", (unsigned)draft[index]);
        canvas_draw_str(canvas, x, 40, text);
        if(index == cursor_byte) {
            int16_t nibble_x = (int16_t)(x + (cursor_nib == 0U ? 0 : 7));
            canvas_draw_frame(canvas, nibble_x, 28, 7, 14);
        }
        if(draft[index] != committed[index]) canvas_draw_dot(canvas, x + 3, 45);
    }
    canvas_draw_str(canvas, 2, 53, "Byte0=A6; byte6 high nibble=0");
    canvas_draw_str(canvas, 2, 63, "Arrows edit  OK commit  Back cancel");
}
int32_t b084_train_canvas_byte_window_editor_app(void* p) {
    UNUSED(p);
    ByteEditorApp app = {.committed = {0xA6U, 0x21U, 0x04U, 0x80U, 0x01U, 0x03U, 0x05U, 0x22U,
                                       0x00U, 0x32U, 0x64U, 0x00U, 0x11U, 0x70U, 0x08U, 0x5CU}};
    memcpy(app.draft, app.committed, sizeof(app.draft));
    app.queue = furi_message_queue_alloc(8U, sizeof(ByteMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        ByteMessage message;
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
