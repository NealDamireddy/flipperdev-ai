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
#define PACK_ITEMS 6U
#define PACK_BUDGET_MAX 12U
typedef struct { uint8_t budget; uint8_t focus; uint8_t eligible; uint8_t chosen; uint8_t best_mask; uint8_t best_value; uint8_t best_count; } PackApp;
static const uint8_t weights[PACK_ITEMS]={7U,5U,4U,3U,2U,1U};
static const uint8_t values[PACK_ITEMS]={13U,10U,8U,6U,3U,1U};
static void solve_pack(PackApp* a){uint8_t best=0U,bv=0U,bc=0U;for(uint8_t mask=0U;mask<(1U<<PACK_ITEMS);mask++){if((mask&~a->eligible)!=0U)continue;uint8_t w=0U,v=0U,c=0U;for(uint8_t i=0U;i<PACK_ITEMS;i++)if((mask&(1U<<i))!=0U){w=(uint8_t)(w+weights[i]);v=(uint8_t)(v+values[i]);c++;}if(w>a->budget)continue;if(v>bv||(v==bv&&c>bc)||(v==bv&&c==bc&&mask<best)){best=mask;bv=v;bc=c;}}a->best_mask=best;a->best_value=bv;a->best_count=bc;}
static void process_input(PackApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyUp&&a->focus>0U)a->focus--;else if(e->key==InputKeyDown&&a->focus+1U<PACK_ITEMS)a->focus++;else if(e->key==InputKeyLeft&&a->budget>0U)a->budget--;else if(e->key==InputKeyRight&&a->budget<PACK_BUDGET_MAX)a->budget++;else if(e->key==InputKeyOk)a->eligible^=(uint8_t)(1U<<a->focus);solve_pack(a);}

int main(void) {
 PackApp a={.budget=10U,.eligible=0x3FU}; solve_pack(&a);
 assert(a.best_mask==26U && a.best_value==19U && a.best_count==3U);
 a.budget=7U; solve_pack(&a); assert(a.best_mask==12U && a.best_value==14U && a.best_count==2U);
 a.budget=10U; a.eligible&=(uint8_t)~(1U<<1U); solve_pack(&a);
 assert(a.best_mask==9U && a.best_value==19U && a.best_count==2U && (a.best_mask&a.eligible)==a.best_mask);
 a.budget=0U; solve_pack(&a); assert(a.best_mask==0U && a.best_value==0U && a.best_count==0U);
 a.budget=10U; InputEvent right={.key=InputKeyOk,.type=InputTypeShort}; a.focus=1U; process_input(&a,&right);
 assert((a.eligible&(1U<<1U))!=0U && a.best_mask==26U);
 return 0;
}
