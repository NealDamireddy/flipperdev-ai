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
#define CHANNEL_COUNT 3U
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t page;
    uint8_t low[CHANNEL_COUNT];
    uint8_t high[CHANNEL_COUNT];
    bool focus_high[CHANNEL_COUNT];
} DashboardApp;
static const uint8_t default_low[CHANNEL_COUNT] = {20U, 30U, 10U};
static const uint8_t default_high[CHANNEL_COUNT] = {70U, 80U, 60U};
static void adjust_endpoint(DashboardApp* app, int8_t direction) {
    uint8_t page = app->page;
    if(app->focus_high[page]) {
        int16_t value = (int16_t)app->high[page] + (int16_t)direction * 5;
        int16_t minimum = (int16_t)app->low[page] + 5;
        if(value < minimum) value = minimum;
        if(value < 0) value = 0;
        if(value > 100) value = 100;
        app->high[page] = (uint8_t)value;
    } else {
        int16_t value = (int16_t)app->low[page] + (int16_t)direction * 5;
        int16_t maximum = (int16_t)app->high[page] - 5;
        if(value > maximum) value = maximum;
        if(value < 0) value = 0;
        if(value > 100) value = 100;
        app->low[page] = (uint8_t)value;
    }
}
static void process_input(DashboardApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyLeft:
        if(app->page > 0U) app->page--;
        break;
    case InputKeyRight:
        if(app->page + 1U < CHANNEL_COUNT) app->page++;
        break;
    case InputKeyUp:
        adjust_endpoint(app, 1);
        break;
    case InputKeyDown:
        adjust_endpoint(app, -1);
        break;
    case InputKeyOk:
        app->focus_high[app->page] = !app->focus_high[app->page];
        break;
    case InputKeyBack:
        app->low[app->page] = default_low[app->page];
        app->high[app->page] = default_high[app->page];
        app->focus_high[app->page] = false;
        break;
    default:
        break;
    }
}

static void send(DashboardApp* a, InputKey k) { InputEvent e={.key=k,.type=InputTypeShort}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 DashboardApp a={.low={20U,30U,10U},.high={70U,80U,60U}};
 send(&a,InputKeyUp); send(&a,InputKeyOk); send(&a,InputKeyDown);
 assert(a.low[0]==25U && a.high[0]==65U && a.focus_high[0]);
 send(&a,InputKeyRight); assert(a.page==1U && a.low[1]==30U && a.high[1]==80U && !a.focus_high[1]);
 send(&a,InputKeyLeft); assert(a.page==0U && a.low[0]==25U && a.high[0]==65U && a.focus_high[0]);
 for(unsigned i=0;i<30;i++) send(&a,InputKeyUp);
 assert(a.high[0]==100U && a.high[0]>=a.low[0]+5U);
 return 0;
}
