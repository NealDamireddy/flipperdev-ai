#include <furi.h>
#include <furi/core/record.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view_port.h>
#include <input/input.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define UNIT_COUNT 3U
typedef enum { WizardUnits, WizardValue } WizardPage;
typedef enum { WizardDraft, WizardSameUnit, WizardZeroValue, WizardCommitted } WizardStatus;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    WizardPage page;
    WizardStatus status;
    uint8_t from_unit;
    uint8_t to_unit;
    bool focus_to;
    uint16_t value;
    bool has_commit;
    uint8_t committed_from;
    uint8_t committed_to;
    uint16_t committed_value;
    uint32_t result_tenths;
} UnitPanelApp;
typedef struct { InputEvent event; } UnitMessage;
static const char* unit_names[UNIT_COUNT] = {"mm", "cm", "in"};
static const uint16_t tenths_mm_per_unit[UNIT_COUNT] = {10U, 100U, 254U};
static uint8_t cycle_unit(uint8_t unit, int8_t direction) {
    if(direction > 0) return (uint8_t)((unit + 1U) % UNIT_COUNT);
    return unit == 0U ? (uint8_t)(UNIT_COUNT - 1U) : (uint8_t)(unit - 1U);
}
static uint32_t convert_to_tenths(uint16_t value, uint8_t from_unit, uint8_t to_unit) {
    uint32_t numerator = (uint32_t)value * tenths_mm_per_unit[from_unit] * 10U;
    numerator += tenths_mm_per_unit[to_unit] / 2U;
    return numerator / tenths_mm_per_unit[to_unit];
}
static void restore_committed_draft(UnitPanelApp* app) {
    if(app->has_commit) {
        app->from_unit = app->committed_from;
        app->to_unit = app->committed_to;
        app->value = app->committed_value;
    } else {
        app->from_unit = 1U;
        app->to_unit = 2U;
        app->value = 25U;
    }
    app->focus_to = false;
    app->page = WizardUnits;
    app->status = WizardDraft;
}
static void commit_conversion(UnitPanelApp* app) {
    if(app->from_unit == app->to_unit) {
        app->status = WizardSameUnit;
        return;
    }
    if(app->value == 0U) {
        app->status = WizardZeroValue;
        return;
    }
    uint32_t result = convert_to_tenths(app->value, app->from_unit, app->to_unit);
    app->committed_from = app->from_unit;
    app->committed_to = app->to_unit;
    app->committed_value = app->value;
    app->result_tenths = result;
    app->has_commit = true;
    app->status = WizardCommitted;
}
static void viewport_input(InputEvent* event, void* context) {
    UnitPanelApp* app = context;
    UnitMessage message = {.event = *event};
    (void)furi_message_queue_put(app->queue, &message, 0U);
}
static void process_input(UnitPanelApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    if(app->page == WizardUnits) {
        switch(event->key) {
        case InputKeyLeft: app->focus_to = false; break;
        case InputKeyRight: app->focus_to = true; break;
        case InputKeyUp:
        case InputKeyDown: {
            int8_t direction = event->key == InputKeyUp ? 1 : -1;
            if(app->focus_to) app->to_unit = cycle_unit(app->to_unit, direction);
            else app->from_unit = cycle_unit(app->from_unit, direction);
            app->status = WizardDraft;
            break;
        }
        case InputKeyOk:
            app->page = WizardValue;
            app->status = WizardDraft;
            break;
        case InputKeyBack:
            restore_committed_draft(app);
            break;
        default: break;
        }
    } else {
        switch(event->key) {
        case InputKeyUp:
            if(app->value < 999U) app->value++;
            app->status = WizardDraft;
            break;
        case InputKeyDown:
            if(app->value > 0U) app->value--;
            app->status = WizardDraft;
            break;
        case InputKeyOk:
            commit_conversion(app);
            break;
        case InputKeyBack:
            app->page = WizardUnits;
            app->status = WizardDraft;
            break;
        default: break;
        }
    }
}
static const char* status_text(WizardStatus status) {
    switch(status) {
    case WizardSameUnit: return "Choose different units";
    case WizardZeroValue: return "Enter a value above zero";
    case WizardCommitted: return "Committed";
    default: return "Draft";
    }
}
static void draw_view(Canvas* canvas, void* context) {
    UnitPanelApp* app = context;
    WizardPage page;
    WizardStatus status;
    uint8_t from_unit, to_unit;
    uint16_t value;
    uint32_t result;
    bool focus_to, has_commit;
    uint8_t committed_from, committed_to;
    uint16_t committed_value;
    if(furi_mutex_acquire(app->mutex, 0U) != FuriStatusOk) return;
    page = app->page;
    status = app->status;
    from_unit = app->from_unit;
    to_unit = app->to_unit;
    value = app->value;
    focus_to = app->focus_to;
    has_commit = app->has_commit;
    committed_from = app->committed_from;
    committed_to = app->committed_to;
    committed_value = app->committed_value;
    result = app->result_tenths;
    if(furi_mutex_release(app->mutex) != FuriStatusOk) return;

    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 9, page == WizardUnits ? "Convert: units" : "Convert: value");
    canvas_set_font(canvas, FontSecondary);
    char text[48];
    snprintf(text, sizeof(text), "From%s %s -> To%s %s", focus_to ? "" : "*", unit_names[from_unit],
             focus_to ? "*" : "", unit_names[to_unit]);
    canvas_draw_str(canvas, 2, 22, text);
    snprintf(text, sizeof(text), "Value %u %s", (unsigned)value, unit_names[from_unit]);
    canvas_draw_str(canvas, 2, 34, text);
    canvas_draw_str(canvas, 2, 46, status_text(status));
    if(has_commit) {
        snprintf(text, sizeof(text), "Saved %u %s = %u.%u %s", (unsigned)committed_value,
                 unit_names[committed_from], (unsigned)(result / 10U), (unsigned)(result % 10U), unit_names[committed_to]);
        canvas_draw_str(canvas, 2, 56, text);
    }
    canvas_draw_str(canvas, 2, 63, page == WizardUnits ? "L/R field Up/Dn unit OK next" : "Up/Dn value OK commit Back units");
}
int32_t b090_train_canvas_two_stage_unit_conversion_app(void* p) {
    UNUSED(p);
    UnitPanelApp app = {.page = WizardUnits, .from_unit = 1U, .to_unit = 2U, .value = 25U};
    app.queue = furi_message_queue_alloc(8U, sizeof(UnitMessage));
    app.mutex = furi_mutex_alloc(FuriMutexTypeNormal);
    ViewPort* viewport = view_port_alloc();
    view_port_set_orientation(viewport, ViewPortOrientationHorizontal);
    view_port_draw_callback_set(viewport, draw_view, &app);
    view_port_input_callback_set(viewport, viewport_input, &app);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, viewport, GuiLayerFullscreen);
    bool running = true;
    while(running) {
        UnitMessage message;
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
