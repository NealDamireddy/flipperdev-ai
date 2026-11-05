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
#define GRAPH_NODES 6U
typedef struct { uint8_t edges[GRAPH_NODES]; uint8_t from; uint8_t to; uint8_t rejected; } GraphApp;
static bool reachable(const GraphApp* a,uint8_t start,uint8_t target){uint8_t seen=(uint8_t)(1U<<start),stack[GRAPH_NODES],top=0U;stack[top++]=start;while(top>0U){uint8_t n=stack[--top];if(n==target)return true;for(uint8_t j=0U;j<GRAPH_NODES;j++)if((a->edges[n]&(1U<<j))!=0U&&(seen&(1U<<j))==0U){seen|=(uint8_t)(1U<<j);stack[top++]=j;}}return false;}
static bool add_edge(GraphApp* a,uint8_t from,uint8_t to){if(from>=GRAPH_NODES||to>=GRAPH_NODES||from==to)return false;if((a->edges[from]&(1U<<to))!=0U)return true;if(reachable(a,to,from))return false;a->edges[from]|=(uint8_t)(1U<<to);return true;}
static void process_input(GraphApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyUp&&a->from>0U)a->from--;else if(e->key==InputKeyDown&&a->from+1U<GRAPH_NODES)a->from++;else if(e->key==InputKeyLeft&&a->to>0U)a->to--;else if(e->key==InputKeyRight&&a->to+1U<GRAPH_NODES)a->to++;else if(e->key==InputKeyOk){a->rejected=(uint8_t)!add_edge(a,a->from,a->to);}}

int main(void) {
 GraphApp a={.edges={0x02U,0x04U,0U,0U,0U,0U}}; uint8_t before[GRAPH_NODES];
 memcpy(before,a.edges,sizeof(before)); assert(reachable(&a,0U,2U));
 assert(!add_edge(&a,2U,0U) && memcmp(before,a.edges,sizeof(before))==0);
 assert(add_edge(&a,2U,3U) && add_edge(&a,3U,4U));
 memcpy(before,a.edges,sizeof(before)); assert(!add_edge(&a,4U,1U));
 assert(memcmp(before,a.edges,sizeof(before))==0);
 assert(!add_edge(&a,3U,3U)); assert(add_edge(&a,0U,1U));
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; a.from=4U;a.to=1U;process_input(&a,&ok);
 assert(a.rejected==1U && (a.edges[4]&0x02U)==0U);
 return 0;
}
