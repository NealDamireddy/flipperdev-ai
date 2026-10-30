#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
enum { PREPARED=1U, ABORTED=2U, COMMITTED=3U };
typedef struct { uint32_t kind; uint32_t id; uint32_t proposal; uint32_t committed; } Event;
typedef struct { uint32_t committed; uint32_t next_id; uint32_t pending_id; uint32_t pending_value; bool pending; } Model;
static bool apply_event(Model* m,const Event* e) {
    if(m==NULL || e==NULL) { return false; }
    if(e->kind==PREPARED) {
        if(m->pending || e->id!=m->next_id || e->committed!=m->committed || e->proposal<10U || e->proposal>100U) { return false; }
        m->pending=true; m->pending_id=e->id; m->pending_value=e->proposal; return true;
    }
    if(!m->pending || e->id!=m->pending_id) { return false; }
    if(e->kind==ABORTED) {
        if(e->committed!=m->committed || e->proposal!=m->pending_value) { return false; }
        m->pending=false; m->next_id++; return true;
    }
    if(e->kind==COMMITTED) {
        if(e->proposal!=m->pending_value || e->committed!=m->pending_value) { return false; }
        m->committed=e->committed; m->pending=false; m->next_id++; return true;
    }
    return false;
}

int main(void){Model m={.committed=20U,.next_id=1U};Event p1={.kind=PREPARED,.id=1U,.proposal=35U,.committed=20U},wrong={.kind=ABORTED,.id=2U,.proposal=35U,.committed=20U},a1={.kind=ABORTED,.id=1U,.proposal=35U,.committed=20U},p2={.kind=PREPARED,.id=2U,.proposal=48U,.committed=20U},c2={.kind=COMMITTED,.id=2U,.proposal=48U,.committed=48U};if(!apply_event(&m,&p1)||apply_event(&m,&wrong)||m.committed!=20U||!apply_event(&m,&a1)||m.committed!=20U)return 1;if(!apply_event(&m,&p2)||m.committed!=20U||!apply_event(&m,&c2)||m.committed!=48U)return 2;return 0;}
