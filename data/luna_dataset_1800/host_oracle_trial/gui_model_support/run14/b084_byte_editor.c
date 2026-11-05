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

static void send(ByteEditorApp* a, InputKey k, InputType t) { InputEvent e={.key=k,.type=t}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 ByteEditorApp a={.committed={0xA6U,0x21U,0x04U,0x80U,0x01U,0x03U,0x05U,0x22U,0x00U,0x32U,0x64U,0x00U,0x11U,0x70U,0x08U,0x5CU}};
 memcpy(a.draft,a.committed,sizeof(a.draft));
 for(unsigned i=0;i<3;i++) send(&a,InputKeyRight,InputTypeShort);
 send(&a,InputKeyUp,InputTypeShort); assert(a.draft[1]==0x22U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.committed[1]==0x22U && a.status==EditCommitted);
 for(unsigned i=0;i<9;i++) send(&a,InputKeyRight,InputTypeShort);
 send(&a,InputKeyUp,InputTypeShort); assert(a.cursor_nibble==12U && a.draft[6]==0x15U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.status==EditBadFlags && a.committed[6]==0x05U);
 send(&a,InputKeyBack,InputTypeShort); assert(a.draft[6]==0x05U);
 for(unsigned i=0;i<12;i++) send(&a,InputKeyLeft,InputTypeShort);
 send(&a,InputKeyUp,InputTypeShort); assert(a.draft[0]==0xB6U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.status==EditBadHeader && a.committed[0]==0xA6U);
 return 0;
}
