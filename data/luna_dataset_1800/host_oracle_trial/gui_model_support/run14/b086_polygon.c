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

static void send(PolygonApp* a, InputKey k, InputType t) { InputEvent e={.key=k,.type=t}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 PolygonApp a={.points={{10U,20U},{50U,20U},{30U,70U}},.count=3U};
 send(&a,InputKeyOk,InputTypeLong);
 assert(a.count==4U && a.selected==1U && a.points[1].x==30U && a.points[1].y==20U);
 send(&a,InputKeyUp,InputTypeShort); assert(a.points[1].y==25U);
 for(unsigned i=0;i<8;i++) send(&a,InputKeyOk,InputTypeLong);
 assert(a.count==POINT_CAPACITY);
 send(&a,InputKeyOk,InputTypeLong); assert(a.count==POINT_CAPACITY);
 for(unsigned i=0;i<10;i++) send(&a,InputKeyBack,InputTypeShort);
 assert(a.count==POINT_MINIMUM && a.selected<POINT_MINIMUM);
 send(&a,InputKeyBack,InputTypeShort); assert(a.count==POINT_MINIMUM);
 return 0;
}
