#include <furi.h>
#include <furi/core/string.h>
#include <lib/toolbox/simple_array.h>
#include <stdint.h>
#include <string.h>

typedef struct { FuriString* key; int32_t value; } HistoryState;
typedef struct { SimpleArray* states; uint32_t count; uint32_t cursor; } History;
static void history_state_init(SimpleArrayElement* element) {
    HistoryState* state=(HistoryState*)element;
    state->key=furi_string_alloc();
    state->value=0;
}
static void history_state_reset(SimpleArrayElement* element) {
    HistoryState* state=(HistoryState*)element;
    furi_string_free(state->key);
    state->key=NULL;
    state->value=0;
}
static void history_state_copy(SimpleArrayElement* element,const SimpleArrayElement* other) {
    HistoryState* destination=(HistoryState*)element;
    const HistoryState* source=(const HistoryState*)other;
    furi_string_set(destination->key,source->key);
    destination->value=source->value;
}
static const SimpleArrayConfig history_config={.init=history_state_init,.reset=history_state_reset,.copy=history_state_copy,.type_size=sizeof(HistoryState)};
static bool history_commit(History* history,const char* key,int32_t value) {
    if(!history || !key || history->cursor+1U>=simple_array_get_count(history->states)) { return false; }
    uint32_t next=history->cursor+1U;
    HistoryState* state=(HistoryState*)simple_array_get(history->states,next);
    furi_string_set_str(state->key,key);
    state->value=value;
    history->cursor=next;
    history->count=next+1U;
    return true;
}
static bool history_undo(History* history) {
    if(!history || history->cursor==0U) { return false; }
    history->cursor--;
    return true;
}
static bool history_redo(History* history) {
    if(!history || history->cursor+1U>=history->count) { return false; }
    history->cursor++;
    return true;
}
static const HistoryState* history_current(const History* history) {
    if(!history || history->cursor>=history->count) { return NULL; }
    return (const HistoryState*)simple_array_cget(history->states,history->cursor);
}
int32_t b073_owned_history_app(void* p) {
    UNUSED(p);
    History history={.states=simple_array_alloc(&history_config),.count=1U,.cursor=0U};
    simple_array_init(history.states,4U);
    HistoryState* initial=(HistoryState*)simple_array_get(history.states,0U);
    furi_string_set_str(initial->key,"mode");
    initial->value=1;
    furi_check(history_commit(&history,"mode",2));
    furi_check(history_commit(&history,"mode",3));
    furi_check(history_undo(&history) && history_current(&history)->value==2);
    furi_check(history_undo(&history) && history_current(&history)->value==1);
    furi_check(!history_undo(&history));
    furi_check(history_redo(&history) && history_current(&history)->value==2);
    furi_check(history_commit(&history,"mode",9));
    furi_check(history_current(&history)->value==9 && !history_redo(&history));
    furi_check(history_undo(&history) && history_current(&history)->value==2);
    furi_check(history_redo(&history) && history_current(&history)->value==9);
    furi_check(furi_string_equal_str(history_current(&history)->key,"mode"));
    simple_array_free(history.states);
    return 0;
}
