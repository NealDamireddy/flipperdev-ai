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

int main(void) {
 BitmapApp a={.bitmap={0x18U,0x18U,0x18U,0x7EU,0xFFU,0x7EU,0x3CU,0x18U}};
 uint8_t rotated[BITMAP_SIDE]; transform_bitmap(a.bitmap,rotated,true);
 const uint8_t expected[BITMAP_SIDE]={0x08U,0x1CU,0x1EU,0xFFU,0xFFU,0x1EU,0x1CU,0x08U};
 assert(memcmp(rotated,expected,sizeof(expected))==0);
 bool running=true; InputEvent rotate={.key=InputKeyOk,.type=InputTypeLong}; process_input(&a,&rotate,&running);
 assert(memcmp(a.bitmap,expected,sizeof(expected))==0 && a.undo_valid);
 InputEvent undo={.key=InputKeyBack,.type=InputTypeShort}; process_input(&a,&undo,&running);
 const uint8_t original[BITMAP_SIDE]={0x18U,0x18U,0x18U,0x7EU,0xFFU,0x7EU,0x3CU,0x18U};
 assert(memcmp(a.bitmap,original,sizeof(original))==0 && !a.undo_valid);
 InputEvent toggle={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&toggle,&running);
 assert(a.bitmap[0]==0x19U); process_input(&a,&undo,&running); assert(a.bitmap[0]==0x18U);
 return 0;
}
