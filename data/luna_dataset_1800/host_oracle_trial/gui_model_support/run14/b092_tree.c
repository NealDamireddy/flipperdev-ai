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
#define TREE_NODES 8U
#define NO_NODE 0xFFU
typedef struct { uint16_t expanded; uint8_t selected; } TreeApp;
static const uint8_t parent_node[TREE_NODES]={0U,0U,0U,1U,1U,0U,5U,5U};
static const uint8_t first_child[TREE_NODES]={1U,3U,NO_NODE,NO_NODE,NO_NODE,6U,NO_NODE,NO_NODE};
static const uint8_t next_sibling[TREE_NODES]={NO_NODE,2U,5U,4U,NO_NODE,NO_NODE,7U,NO_NODE};
static void append_visible(uint8_t node,uint16_t expanded,uint8_t* out,uint8_t* count){out[(*count)++]=node;if((expanded&(uint16_t)(1U<<node))==0U)return;uint8_t child=first_child[node];while(child!=NO_NODE){append_visible(child,expanded,out,count);child=next_sibling[child];}}
static uint8_t visible_nodes(uint16_t expanded,uint8_t* out){uint8_t n=0U;append_visible(0U,expanded,out,&n);return n;}
static void tree_move(TreeApp* a,int8_t direction){uint8_t v[TREE_NODES];uint8_t n=visible_nodes(a->expanded,v),i=0U;while(i<n&&v[i]!=a->selected)i++;if(direction<0&&i>0U)a->selected=v[i-1U];if(direction>0&&i+1U<n)a->selected=v[i+1U];}
static void tree_collapse(TreeApp* a){uint16_t bit=(uint16_t)(1U<<a->selected);if((a->expanded&bit)!=0U){a->expanded&=(uint16_t)~bit;return;}if(a->selected!=0U){uint8_t p=parent_node[a->selected];a->expanded&=(uint16_t)~(1U<<p);a->selected=p;}}
static void process_input(TreeApp* a,const InputEvent* e){if(e->type!=InputTypeShort)return;if(e->key==InputKeyUp)tree_move(a,-1);else if(e->key==InputKeyDown)tree_move(a,1);else if(e->key==InputKeyRight&&first_child[a->selected]!=NO_NODE)a->expanded|=(uint16_t)(1U<<a->selected);else if(e->key==InputKeyLeft||e->key==InputKeyBack)tree_collapse(a);}

int main(void) {
 TreeApp a={.expanded=1U,.selected=0U}; uint8_t v[TREE_NODES];
 assert(visible_nodes(a.expanded,v)==4U && v[0]==0U && v[1]==1U && v[2]==2U && v[3]==5U);
 InputEvent down={.key=InputKeyDown,.type=InputTypeShort}; process_input(&a,&down); assert(a.selected==1U);
 InputEvent right={.key=InputKeyRight,.type=InputTypeShort}; process_input(&a,&right);
 assert(visible_nodes(a.expanded,v)==6U && v[2]==3U && v[3]==4U);
 process_input(&a,&down); assert(a.selected==3U);
 InputEvent left={.key=InputKeyLeft,.type=InputTypeShort}; process_input(&a,&left);
 assert(a.selected==1U && (a.expanded&(1U<<1U))==0U);
 assert(visible_nodes(a.expanded,v)==4U && v[0]==0U && v[1]==1U && v[2]==2U && v[3]==5U);
 process_input(&a,&right); assert(visible_nodes(a.expanded,v)==6U && a.selected==1U);
 return 0;
}
