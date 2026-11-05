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
#define ITEM_COUNT 8U
typedef struct { uint8_t selected_mask; uint8_t anchor_id; uint8_t cursor_id; uint8_t filter; } FilterApp;
static const uint8_t item_ids[ITEM_COUNT]={11U,12U,13U,14U,15U,16U,17U,18U};
static const uint8_t item_group[ITEM_COUNT]={0U,1U,0U,1U,0U,1U,0U,1U};
static bool item_visible(uint8_t index,uint8_t filter){return filter==0U||item_group[index]==(uint8_t)(filter-1U);}
static int8_t item_index(uint8_t id){for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_ids[i]==id)return (int8_t)i;return -1;}
static uint8_t first_visible(uint8_t filter){for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,filter))return item_ids[i];return 0U;}
static uint8_t visible_next(uint8_t id,uint8_t filter,int8_t dir){int8_t i=item_index(id);if(i<0)return first_visible(filter);for(int8_t j=(int8_t)(i+dir);j>=0&&j<(int8_t)ITEM_COUNT;j=(int8_t)(j+dir))if(item_visible((uint8_t)j,filter))return item_ids[j];return id;}
static void change_filter(FilterApp* a,uint8_t f){a->filter=f;int8_t anchor=item_index(a->anchor_id);if(anchor>=0&&item_visible((uint8_t)anchor,f))a->cursor_id=a->anchor_id;else a->cursor_id=first_visible(f);}
static void toggle_visible(FilterApp* a){bool all=true;for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,a->filter)&&(a->selected_mask&(1U<<i))==0U)all=false;for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,a->filter)){if(all)a->selected_mask&=(uint8_t)~(1U<<i);else a->selected_mask|=(uint8_t)(1U<<i);}}
static void process_input(FilterApp* a,const InputEvent* e){if(e->key==InputKeyOk&&e->type==InputTypeLong){toggle_visible(a);return;}if(e->type!=InputTypeShort)return;if(e->key==InputKeyLeft)a->filter=(uint8_t)((a->filter+2U)%3U),change_filter(a,a->filter);else if(e->key==InputKeyRight)change_filter(a,(uint8_t)((a->filter+1U)%3U));else if(e->key==InputKeyUp)a->cursor_id=visible_next(a->cursor_id,a->filter,-1);else if(e->key==InputKeyDown)a->cursor_id=visible_next(a->cursor_id,a->filter,1);else if(e->key==InputKeyOk){if(e->type==InputTypeShort){int8_t i=item_index(a->cursor_id);if(i>=0)a->selected_mask^=(uint8_t)(1U<<i);a->anchor_id=a->cursor_id;}else toggle_visible(a);}else if(e->key==InputKeyBack){for(uint8_t i=0U;i<ITEM_COUNT;i++)if(item_visible(i,a->filter))a->selected_mask&=(uint8_t)~(1U<<i);}}

static void send(FilterApp* a,InputKey k,InputType t){InputEvent e={.key=k,.type=t};process_input(a,&e);}
int main(void) {
 FilterApp a={.anchor_id=11U,.cursor_id=11U};
 send(&a,InputKeyOk,InputTypeShort); assert(a.selected_mask==1U && a.anchor_id==11U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.filter==1U && a.cursor_id==11U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.filter==2U && a.cursor_id==12U && a.anchor_id==11U && a.selected_mask==1U);
 send(&a,InputKeyOk,InputTypeLong); assert(a.selected_mask==0xABU && a.anchor_id==11U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.filter==0U && a.cursor_id==11U && a.selected_mask==0xABU);
 send(&a,InputKeyOk,InputTypeLong); assert(a.selected_mask==0xFFU);
 send(&a,InputKeyOk,InputTypeLong); assert(a.selected_mask==0U && a.anchor_id==11U);
 send(&a,InputKeyLeft,InputTypeShort); assert(a.filter==2U && a.cursor_id==12U);
 send(&a,InputKeyBack,InputTypeShort); assert(a.selected_mask==0U);
 return 0;
}
