#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
enum { SLOTS=2U, BYTES=4U, SLOT_RESULT=1U };
typedef struct { bool busy; uint32_t generation; } SlotState;
typedef struct { uint8_t bytes[SLOTS][BYTES]; uint32_t length[SLOTS]; SlotState state[SLOTS]; } Pool;

typedef struct { uint32_t kind; uint32_t slot; uint32_t generation; uint32_t sum; } Event;

static bool claim(SlotState* s,uint32_t generation) {
    if(s==NULL || s->busy || generation==0U || generation<=s->generation) { return false; }
    s->busy=true; s->generation=generation; return true;
}
static bool release_slot(SlotState* s,uint32_t generation) {
    if(s==NULL || !s->busy || s->generation!=generation) { return false; }
    s->busy=false; return true;
}

static bool accept_event(Pool* pool,const Event* event,const uint32_t expected[SLOTS]) {
    if(pool==NULL || event==NULL || expected==NULL || event->kind!=SLOT_RESULT || event->slot>=SLOTS) { return false; }
    if(!pool->state[event->slot].busy || pool->state[event->slot].generation!=event->generation) { return false; }
    if(event->sum!=expected[event->slot]) { return false; }
    return release_slot(&pool->state[event->slot],event->generation);
}

int main(void){SlotState s={0};if(!claim(&s,4U)||claim(&s,5U)||release_slot(&s,3U)||!s.busy||s.generation!=4U)return 1;if(!release_slot(&s,4U)||!claim(&s,5U))return 2;Pool pool={0};pool.state[0]=s;pool.state[0].generation=5U;pool.state[0].busy=true;uint32_t expected[2]={9U,0U};Event stale={.kind=SLOT_RESULT,.slot=0U,.generation=4U,.sum=9U};if(accept_event(&pool,&stale,expected)||!pool.state[0].busy)return 3;Event valid={.kind=SLOT_RESULT,.slot=0U,.generation=5U,.sum=9U};if(!accept_event(&pool,&valid,expected)||pool.state[0].busy)return 4;return 0;}
