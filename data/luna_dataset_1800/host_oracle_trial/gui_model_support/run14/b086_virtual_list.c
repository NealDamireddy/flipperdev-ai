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
#define ITEM_CAPACITY 10U
#define VISIBLE_ROWS 5U
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint16_t ids[ITEM_CAPACITY];
    uint16_t next_id;
    uint8_t count;
    uint8_t selected;
    uint8_t first_visible;
} VirtualListApp;
static void keep_selection_visible(VirtualListApp* app) {
    if(app->selected < app->first_visible) app->first_visible = app->selected;
    if(app->selected >= app->first_visible + VISIBLE_ROWS) {
        app->first_visible = (uint8_t)(app->selected - VISIBLE_ROWS + 1U);
    }
    uint8_t max_first = app->count > VISIBLE_ROWS ? (uint8_t)(app->count - VISIBLE_ROWS) : 0U;
    if(app->first_visible > max_first) app->first_visible = max_first;
}
static void insert_after_selection(VirtualListApp* app) {
    if(app->count >= ITEM_CAPACITY) return;
    uint8_t insert_at = (uint8_t)(app->selected + 1U);
    for(uint8_t i = app->count; i > insert_at; i--) app->ids[i] = app->ids[i - 1U];
    app->ids[insert_at] = app->next_id++;
    app->count++;
    keep_selection_visible(app);
}
static void delete_selection(VirtualListApp* app) {
    if(app->count <= 1U) return;
    for(uint8_t i = app->selected; i + 1U < app->count; i++) app->ids[i] = app->ids[i + 1U];
    app->count--;
    if(app->selected >= app->count) app->selected = (uint8_t)(app->count - 1U);
    keep_selection_visible(app);
}
static void process_input(VirtualListApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp:
        if(app->selected > 0U) app->selected--;
        keep_selection_visible(app);
        break;
    case InputKeyDown:
        if(app->selected + 1U < app->count) app->selected++;
        keep_selection_visible(app);
        break;
    case InputKeyOk:
        insert_after_selection(app);
        break;
    case InputKeyBack:
        delete_selection(app);
        break;
    default:
        break;
    }
}

static void send(VirtualListApp* a, InputKey k) { InputEvent e={.key=k,.type=InputTypeShort}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 VirtualListApp a={.ids={10U,20U,30U,40U},.next_id=41U,.count=4U};
 send(&a,InputKeyDown); assert(a.ids[a.selected]==20U);
 send(&a,InputKeyOk); assert(a.ids[a.selected]==20U && a.ids[2]==41U);
 send(&a,InputKeyBack); assert(a.ids[a.selected]==41U && a.count==4U);
 a=(VirtualListApp){.ids={10U,20U,30U,40U},.next_id=41U,.count=4U};
 for(unsigned i=0;i<6;i++) send(&a,InputKeyOk);
 assert(a.count==ITEM_CAPACITY && a.ids[0]==10U && a.ids[6]==41U);
 for(unsigned i=0;i<6;i++) send(&a,InputKeyDown);
 assert(a.selected==6U && a.ids[a.selected]==41U && a.first_visible==2U);
 send(&a,InputKeyOk); assert(a.count==ITEM_CAPACITY && a.ids[a.selected]==41U);
 send(&a,InputKeyBack); assert(a.count==9U && a.ids[a.selected]==20U);
 return 0;
}
