#include <furi.h>
#include <gui/gui.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>

typedef enum {
    MessageInput,
    MessageAscii,
} MessageKind;

typedef struct {
    MessageKind kind;
    union {
        InputEvent input;
        AsciiEvent ascii;
    } event;
} UiMessage;

typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    char draft[10];
    char draw_draft[10];
    uint8_t length;
    uint8_t rgba[4];
    uint8_t draw_rgba[4];
    bool has_value;
    bool error;
    bool overflow;
    bool draw_has_value;
    bool draw_error;
} AppState;

static int hex_nibble(uint8_t value) {
    if(value >= '0' && value <= '9') {
        return (int)(value - '0');
    }
    if(value >= 'A' && value <= 'F') {
        return (int)(value - 'A') + 10;
    }
    if(value >= 'a' && value <= 'f') {
        return (int)(value - 'a') + 10;
    }
    return -1;
}

static bool parse_color(const char* text, size_t length, uint8_t rgba[4]) {
    size_t offset = length > 0U && text[0] == '#' ? 1U : 0U;
    size_t digits = length - offset;
    if(digits != 6U && digits != 8U) {
        return false;
    }
    uint8_t staged[4] = {0U, 0U, 0U, 0xFFU};
    size_t components = digits / 2U;
    for(size_t i = 0U; i < components; i++) {
        int high = hex_nibble((uint8_t)text[offset + i * 2U]);
        int low = hex_nibble((uint8_t)text[offset + i * 2U + 1U]);
        if(high < 0 || low < 0) {
            return false;
        }
        staged[i] = (uint8_t)((high << 4) | low);
    }
    memcpy(rgba, staged, sizeof(staged));
    return true;
}

static void verify_color_parser(void) {
    uint8_t value[4] = {0U, 0U, 0U, 0U};
    furi_check(parse_color("12A0ff", 6U, value));
    furi_check(value[0] == 0x12U && value[1] == 0xA0U && value[2] == 0xFFU && value[3] == 0xFFU);
    furi_check(parse_color("#12a0Ff7E", 9U, value));
    furi_check(value[0] == 0x12U && value[1] == 0xA0U && value[2] == 0xFFU && value[3] == 0x7EU);
    uint8_t before[4];
    memcpy(before, value, sizeof(before));
    furi_check(!parse_color("##12A0FF", 8U, value));
    furi_check(memcmp(value, before, sizeof(before)) == 0);
    furi_check(!parse_color("12A0FG", 6U, value));
    furi_check(memcmp(value, before, sizeof(before)) == 0);
    furi_check(!parse_color("#12A0FF7E0", 10U, value));
    furi_check(memcmp(value, before, sizeof(before)) == 0);
}

static void commit_draft(AppState* app) {
    uint8_t staged[4];
    if(app->overflow || !parse_color(app->draft, app->length, staged)) {
        app->error = true;
        return;
    }
    memcpy(app->rgba, staged, sizeof(staged));
    app->has_value = true;
    app->error = false;
}

static void draw_view(Canvas* canvas, void* context) {
    AppState* app = context;
    if(furi_mutex_acquire(app->mutex, 0U) == FuriStatusOk) {
        memcpy(app->draw_draft, app->draft, sizeof(app->draw_draft));
        memcpy(app->draw_rgba, app->rgba, sizeof(app->draw_rgba));
        app->draw_has_value = app->has_value;
        app->draw_error = app->error;
        furi_mutex_release(app->mutex);
    }
    char draft[10];
    uint8_t rgba[4];
    memcpy(draft, app->draw_draft, sizeof(draft));
    memcpy(rgba, app->draw_rgba, sizeof(rgba));
    bool has_value = app->draw_has_value;
    bool error = app->draw_error;
    size_t width = canvas_width(canvas);
    size_t height = canvas_height(canvas);
    if(width < 24U || height < 30U) {
        return;
    }
    canvas_clear(canvas);
    canvas_draw_str(canvas, 2U, 9U, "RGBA hex editor");
    canvas_draw_frame(canvas, 2U, 16U, width - 4U, 14U);
    canvas_draw_str(canvas, 5U, 26U, draft);
    char value[32];
    if(has_value) {
        snprintf(value, sizeof(value), "%02X %02X %02X %02X", (unsigned)rgba[0], (unsigned)rgba[1], (unsigned)rgba[2], (unsigned)rgba[3]);
    } else {
        snprintf(value, sizeof(value), "No committed value");
    }
    canvas_draw_str(canvas, 3U, 43U, value);
    canvas_draw_str(canvas, 3U, 58U, error ? "Invalid: old value kept" : "RGB or RGBA; Enter saves");
}

static void process_message(AppState* app, const UiMessage* message) {
    if(message->kind == MessageInput) {
        if(message->event.input.type == InputTypeShort && message->event.input.key == InputKeyBack) {
            app->length = 0U;
            app->draft[0] = '\0';
            app->error = false;
            app->overflow = false;
        }
        return;
    }
    uint8_t value = message->event.ascii.value;
    if(value == AsciiValueBS) {
        if(app->length > 0U) {
            app->length--;
            app->draft[app->length] = '\0';
        }
        app->overflow = false;
        app->error = false;
    } else if(value == AsciiValueCR) {
        commit_draft(app);
    } else if(value >= 0x20U && value <= 0x7EU) {
        if(app->length < sizeof(app->draft) - 1U) {
            app->draft[app->length] = (char)value;
            app->length++;
            app->draft[app->length] = '\0';
            app->error = false;
        } else {
            app->overflow = true;
            app->error = true;
        }
    }
}

static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = MessageInput};
    message.event.input = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
}

static bool ascii_callback(AsciiEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = MessageAscii};
    message.event.ascii = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
    return true;
}

int32_t b036_train_canvas_hex_entry_app(void* p) {
    UNUSED(p);
    verify_color_parser();
    AppState app = {.draft = "", .draw_draft = "", .rgba = {0U, 0U, 0U, 0U}, .draw_rgba = {0U, 0U, 0U, 0U}};
    app.queue = furi_message_queue_alloc(32U, sizeof(UiMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, input_callback, &app);
    view_port_ascii_callback_set(viewport, ascii_callback, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        UiMessage message;
        if(furi_message_queue_get(app.queue, &message, FuriWaitForever) != FuriStatusOk) {
            break;
        }
        furi_check(furi_mutex_acquire(app.mutex, FuriWaitForever) == FuriStatusOk);
        if(message.kind == MessageInput && message.event.input.key == InputKeyBack && message.event.input.type == InputTypeLong) {
            running = false;
        } else {
            process_message(&app, &message);
        }
        furi_check(furi_mutex_release(app.mutex) == FuriStatusOk);
        if(running) {
            view_port_update(viewport);
        }
    }
    gui_remove_view_port(gui, viewport);
    view_port_free(viewport);
    furi_record_close(RECORD_GUI);
    furi_mutex_free(app.mutex);
    furi_message_queue_free(app.queue);
    return 0;
}
