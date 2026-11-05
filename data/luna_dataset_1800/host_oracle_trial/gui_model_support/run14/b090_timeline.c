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
#define SEGMENT_CAPACITY 8U
#define TOTAL_DURATION 60U
typedef struct { uint8_t id; uint8_t duration; } Segment;
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    Segment segments[SEGMENT_CAPACITY];
    Segment undo_segments[SEGMENT_CAPACITY];
    uint8_t count;
    uint8_t selected;
    uint8_t next_id;
    uint8_t undo_count;
    uint8_t undo_selected;
    uint8_t undo_next_id;
    bool undo_valid;
} TimelineApp;
static void save_undo(TimelineApp* app) {
    memcpy(app->undo_segments, app->segments, sizeof(app->undo_segments));
    app->undo_count = app->count;
    app->undo_selected = app->selected;
    app->undo_next_id = app->next_id;
    app->undo_valid = true;
}
static void undo_last(TimelineApp* app) {
    if(!app->undo_valid) return;
    memcpy(app->segments, app->undo_segments, sizeof(app->segments));
    app->count = app->undo_count;
    app->selected = app->undo_selected;
    app->next_id = app->undo_next_id;
    app->undo_valid = false;
}
static uint16_t timeline_total(const Segment* segments, uint8_t count) {
    uint16_t total = 0U;
    for(uint8_t i = 0U; i < count; i++) total = (uint16_t)(total + segments[i].duration);
    return total;
}
static void split_selected(TimelineApp* app) {
    if(app->count >= SEGMENT_CAPACITY) return;
    Segment* selected = &app->segments[app->selected];
    if(selected->duration < 2U) return;
    save_undo(app);
    uint8_t first = (uint8_t)(selected->duration / 2U);
    uint8_t second = (uint8_t)(selected->duration - first);
    uint8_t insert_at = (uint8_t)(app->selected + 1U);
    for(uint8_t i = app->count; i > insert_at; i--) app->segments[i] = app->segments[i - 1U];
    app->segments[app->selected].duration = first;
    app->segments[insert_at] = (Segment){.id = app->next_id++, .duration = second};
    app->count++;
}
static void reorder_selected(TimelineApp* app, int8_t direction) {
    if(direction < 0) {
        if(app->selected == 0U) return;
        save_undo(app);
        Segment tmp = app->segments[app->selected - 1U];
        app->segments[app->selected - 1U] = app->segments[app->selected];
        app->segments[app->selected] = tmp;
        app->selected--;
    } else {
        if(app->selected + 1U >= app->count) return;
        save_undo(app);
        Segment tmp = app->segments[app->selected + 1U];
        app->segments[app->selected + 1U] = app->segments[app->selected];
        app->segments[app->selected] = tmp;
        app->selected++;
    }
}
static void merge_selected(TimelineApp* app) {
    if(app->count <= 1U) return;
    save_undo(app);
    if(app->selected + 1U < app->count) {
        app->segments[app->selected].duration = (uint8_t)(app->segments[app->selected].duration + app->segments[app->selected + 1U].duration);
        for(uint8_t i = app->selected + 1U; i + 1U < app->count; i++) app->segments[i] = app->segments[i + 1U];
        app->count--;
    } else {
        uint8_t previous = (uint8_t)(app->selected - 1U);
        app->segments[previous].duration = (uint8_t)(app->segments[previous].duration + app->segments[app->selected].duration);
        app->selected = previous;
        app->count--;
    }
}
static void process_input(TimelineApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->key == InputKeyOk && event->type == InputTypeLong) {
        undo_last(app);
        return;
    }
    if(event->type != InputTypeShort) return;
    switch(event->key) {
    case InputKeyUp:
        if(app->selected > 0U) app->selected--;
        break;
    case InputKeyDown:
        if(app->selected + 1U < app->count) app->selected++;
        break;
    case InputKeyLeft:
        reorder_selected(app, -1);
        break;
    case InputKeyRight:
        reorder_selected(app, 1);
        break;
    case InputKeyOk:
        split_selected(app);
        break;
    case InputKeyBack:
        merge_selected(app);
        break;
    default:
        break;
    }
}

static void send(TimelineApp* a, InputKey k, InputType t) { InputEvent e={.key=k,.type=t}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 TimelineApp a={.segments={{1U,10U},{2U,20U},{3U,30U}},.count=3U,.next_id=4U};
 send(&a,InputKeyDown,InputTypeShort); assert(a.selected==1U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.count==4U && a.segments[1].duration==10U && a.segments[2].id==4U && timeline_total(a.segments,a.count)==60U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.selected==2U && a.segments[2].id==2U);
 send(&a,InputKeyBack,InputTypeShort); assert(a.count==3U && a.segments[2].duration==40U && timeline_total(a.segments,a.count)==60U);
 send(&a,InputKeyOk,InputTypeLong); assert(a.count==4U && a.segments[2].id==2U && a.segments[2].duration==10U && a.selected==2U && timeline_total(a.segments,a.count)==60U);
 send(&a,InputKeyOk,InputTypeLong); assert(a.count==4U && a.segments[2].id==2U && a.segments[2].duration==10U && a.selected==2U);
 while(a.count<SEGMENT_CAPACITY) {
  uint8_t largest=0U;
  for(uint8_t i=1U;i<a.count;i++) if(a.segments[i].duration>a.segments[largest].duration) largest=i;
  if(a.segments[largest].duration<2U) break;
  a.selected=largest; split_selected(&a);
  assert(timeline_total(a.segments,a.count)==60U);
 }
 assert(a.count==SEGMENT_CAPACITY && timeline_total(a.segments,a.count)==60U);
 uint8_t one_tick=0U;
 for(uint8_t i=0U;i<a.count;i++) if(a.segments[i].duration==1U) one_tick=i;
 a.selected=one_tick; split_selected(&a); assert(a.count==SEGMENT_CAPACITY && timeline_total(a.segments,a.count)==60U);
 a.selected=0U; reorder_selected(&a,-1); assert(a.selected==0U && timeline_total(a.segments,a.count)==60U);
 while(a.count>1U) { a.selected=0U; merge_selected(&a); assert(timeline_total(a.segments,a.count)==60U); }
 merge_selected(&a); assert(a.count==1U && timeline_total(a.segments,a.count)==60U);
 return 0;
}
