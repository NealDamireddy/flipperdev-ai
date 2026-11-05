#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef struct FuriMessageQueue FuriMessageQueue;
typedef struct FuriMutex FuriMutex;
typedef enum {
    InputKeyUp,
    InputKeyDown,
    InputKeyRight,
    InputKeyLeft,
    InputKeyOk,
    InputKeyBack,
    InputKeyMAX, /**< Special value */
} InputKey;
typedef enum {
    InputTypePress, /**< Press event, emitted after debounce */
    InputTypeRelease, /**< Release event, emitted after debounce */
    InputTypeShort, /**< Short event, emitted after InputTypeRelease done within INPUT_LONG_PRESS interval */
    InputTypeLong, /**< Long event, emitted after INPUT_LONG_PRESS_COUNTS interval, asynchronous to InputTypeRelease  */
    InputTypeRepeat, /**< Repeat event, emitted with INPUT_LONG_PRESS_COUNTS period after InputTypeLong event */
    InputTypeMAX, /**< Special value for exceptional */
} InputType;
typedef struct {
    union {
        uint32_t sequence;
        struct {
            uint8_t sequence_source   : 2;
            uint32_t sequence_counter : 30;
        };
    };
    InputKey key;
    InputType type;
} InputEvent;
typedef struct {
    uint8_t value;
} AsciiEvent;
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

static void send(UnitPanelApp* a, InputKey k) { InputEvent e={.key=k,.type=InputTypeShort}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 UnitPanelApp a={.page=WizardUnits,.from_unit=1U,.to_unit=2U,.value=25U};
 send(&a,InputKeyOk); assert(a.page==WizardValue); send(&a,InputKeyOk);
 assert(a.status==WizardCommitted && a.has_commit && a.result_tenths==98U && a.committed_value==25U);
 send(&a,InputKeyBack); send(&a,InputKeyRight); send(&a,InputKeyUp); send(&a,InputKeyUp); assert(a.from_unit==1U && a.to_unit==1U);
 send(&a,InputKeyOk); send(&a,InputKeyOk); assert(a.status==WizardSameUnit && a.result_tenths==98U && a.committed_value==25U);
 send(&a,InputKeyBack); send(&a,InputKeyDown); assert(a.to_unit==0U); send(&a,InputKeyOk);
 for(unsigned i=0;i<25;i++) send(&a,InputKeyDown);
 assert(a.value==0U);
 send(&a,InputKeyOk);
 assert(a.status==WizardZeroValue && a.result_tenths==98U && a.committed_to==2U);
 send(&a,InputKeyUp); send(&a,InputKeyOk); assert(a.status==WizardCommitted && a.committed_value==1U && a.result_tenths==100U);
 assert(convert_to_tenths(999U,2U,0U)==253746U);
 return 0;
}
