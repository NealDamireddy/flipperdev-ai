#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
enum { JOBS=3U, TERMINAL=1U, CLOSE_ACK=2U, BAD_STATUS=-5 };
typedef struct { uint32_t kind; uint32_t id; int32_t status; uint32_t value; uint32_t count; } Event;
typedef struct { uint32_t mask; bool closed; int32_t status[JOBS]; uint32_t values[JOBS]; } Summary;
static uint32_t slot_for(uint32_t id) {
    if(id==41U) { return 0U; } if(id==17U) { return 1U; } if(id==29U) { return 2U; } return JOBS;
}
static bool collect(Summary* s,const Event* e) {
    if(s==NULL || e==NULL) { return false; }
    if(e->kind==CLOSE_ACK) { if(s->closed || e->count!=JOBS) { return false; } s->closed=true; return true; }
    if(e->kind!=TERMINAL) { return false; }
    uint32_t slot=slot_for(e->id); if(slot>=JOBS || (s->mask&(1U<<slot))!=0U) { return false; }
    s->status[slot]=e->status; s->values[slot]=e->value; s->mask|=1U<<slot; return true;
}

int main(void){Summary s={0};Event a={.kind=TERMINAL,.id=29U,.status=BAD_STATUS},b={.kind=TERMINAL,.id=17U,.value=24U},c={.kind=TERMINAL,.id=41U,.value=15U},ack={.kind=CLOSE_ACK,.count=3U};if(!collect(&s,&a)||!collect(&s,&c)||!collect(&s,&b)||!collect(&s,&ack))return 1;if(s.mask!=7U||!s.closed||s.values[0]!=15U||s.values[1]!=24U||s.status[2]!=BAD_STATUS)return 2;if(collect(&s,&c))return 3;return 0;}
