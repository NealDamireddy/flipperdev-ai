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
#define CURVE_POINTS 4U
typedef struct { uint8_t x; uint8_t y; } CurvePoint;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    CurvePoint points[CURVE_POINTS];
    uint8_t selected;
} CurveApp;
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

int main(void) {
 CurveApp a={.points={{10U,20U},{35U,45U},{65U,55U},{90U,80U}}};
 assert(interpolate(a.points,0U)==20U && interpolate(a.points,20U)==30U && interpolate(a.points,50U)==50U && interpolate(a.points,80U)==70U && interpolate(a.points,100U)==80U);
 bool running=true; InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok,&running);
 InputEvent left={.key=InputKeyLeft,.type=InputTypeShort};
 for(unsigned i=0;i<5;i++) process_input(&a,&left,&running);
 assert(a.selected==1U && a.points[1].x==15U && a.points[1].x-a.points[0].x==5U);
 process_input(&a,&left,&running); assert(a.points[1].x==15U);
 return 0;
}
