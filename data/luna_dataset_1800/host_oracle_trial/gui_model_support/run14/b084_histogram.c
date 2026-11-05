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
#define VALUE_COUNT 24U
#define FINE_BINS 8U
#define MIN_VALUE (-16)
typedef struct {
    FuriMessageQueue* queue;
    FuriMutex* mutex;
    uint8_t selected_bin;
    uint8_t resolution_index;
    uint8_t watched_fine_bins;
} HistogramApp;
static const int8_t values[VALUE_COUNT] = {
    -15, -12, -11, -8, -7, -6, -3, -2, -1, 0, 1, 2,
    3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 15,
};
static const uint8_t widths[] = {4U, 8U, 16U};
static uint8_t bin_count(uint8_t width) {
    return (uint8_t)(32U / width);
}
static uint8_t count_values(uint8_t bin, uint8_t width) {
    int16_t low = (int16_t)(MIN_VALUE + (int16_t)bin * width);
    int16_t high = (int16_t)(low + width);
    uint8_t count = 0U;
    for(uint8_t i = 0U; i < VALUE_COUNT; i++) {
        if(values[i] >= low && values[i] < high) count++;
    }
    return count;
}
static uint8_t fine_mask_for_bin(uint8_t bin, uint8_t width) {
    uint8_t fine_per_bin = (uint8_t)(width / 4U);
    uint8_t first = (uint8_t)(bin * fine_per_bin);
    uint8_t mask = 0U;
    for(uint8_t i = 0U; i < fine_per_bin; i++) mask |= (uint8_t)(1U << (first + i));
    return mask;
}
static void process_input(HistogramApp* app, const InputEvent* event, bool* running) {
    if(event->key == InputKeyBack && event->type == InputTypeLong) {
        *running = false;
        return;
    }
    if(event->type != InputTypeShort) return;
    uint8_t width = widths[app->resolution_index];
    switch(event->key) {
    case InputKeyLeft:
        if(app->selected_bin > 0U) app->selected_bin--;
        break;
    case InputKeyRight:
        if(app->selected_bin + 1U < bin_count(width)) app->selected_bin++;
        break;
    case InputKeyUp:
    case InputKeyDown: {
        int16_t old_low = (int16_t)(MIN_VALUE + (int16_t)app->selected_bin * width);
        uint8_t next_index = app->resolution_index;
        if(event->key == InputKeyUp && next_index < 2U) next_index++;
        if(event->key == InputKeyDown && next_index > 0U) next_index--;
        uint8_t new_width = widths[next_index];
        int16_t anchored = (int16_t)(old_low - MIN_VALUE);
        app->selected_bin = (uint8_t)(anchored / new_width);
        app->resolution_index = next_index;
        break;
    }
    case InputKeyOk: {
        uint8_t mask = fine_mask_for_bin(app->selected_bin, width);
        if((app->watched_fine_bins & mask) == mask) {
            app->watched_fine_bins &= (uint8_t)~mask;
        } else {
            app->watched_fine_bins |= mask;
        }
        break;
    }
    case InputKeyBack:
        app->watched_fine_bins = 0U;
        break;
    default:
        break;
    }
}

int main(void) {
 HistogramApp a={0}; bool running=true;
 assert(count_values(0U,4U)==1U && count_values(1U,4U)==2U && count_values(7U,4U)==3U);
 for(unsigned i=0;i<2;i++){ InputEvent e={.key=InputKeyUp,.type=InputTypeShort}; process_input(&a,&e,&running); }
 assert(a.resolution_index==2U && a.selected_bin==0U);
 InputEvent right={.key=InputKeyRight,.type=InputTypeShort}; process_input(&a,&right,&running);
 assert(a.selected_bin==1U && count_values(a.selected_bin,widths[a.resolution_index])==15U);
 for(unsigned i=0;i<2;i++){ InputEvent e={.key=InputKeyDown,.type=InputTypeShort}; process_input(&a,&e,&running); }
 assert(a.resolution_index==0U && a.selected_bin==4U && count_values(4U,4U)==4U);
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok,&running);
 assert(a.watched_fine_bins==(uint8_t)(1U<<4));
 InputEvent up={.key=InputKeyUp,.type=InputTypeShort}; process_input(&a,&up,&running);
 assert(a.selected_bin==2U && (a.watched_fine_bins & 0x30U)==0x10U);
 InputEvent back={.key=InputKeyBack,.type=InputTypeShort}; process_input(&a,&back,&running);
 assert(a.watched_fine_bins==0U);
 return 0;
}
