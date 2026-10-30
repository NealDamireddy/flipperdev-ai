import json
from pathlib import Path
root=Path('data/luna_dataset_1800')
info=json.loads((root/'train_expansion_round2_review.json').read_text())['groups']['scene_manager']['source_info']
paths=['applications/services/gui/scene_manager.h','applications/services/gui/scene_manager.c']
commit=next(iter(info.values()))['git_commit']
seed={'candidate_id':'host_scene_manager_state_probe','task_family':'gui_scene_manager_state_transitions','source_paths':paths,'sha256_hashes':{p:info[p]['pinned_sha256'] for p in paths}}
code=r'''#include <furi.h>
#include <applications/services/gui/scene_manager.h>

typedef struct { int trace[64]; size_t count; bool consume_back; } Probe;
static void push(Probe* p, int value) { furi_check(p->count < 64U); p->trace[p->count++] = value; }
#define DEFINE_SCENE(n) \
static void enter_##n(void* c) { push((Probe*)c, 10 + (n)); } \
static void exit_##n(void* c) { push((Probe*)c, 20 + (n)); } \
static bool event_##n(void* c, SceneManagerEvent e) { \
    Probe* p = (Probe*)c; \
    if(e.type == SceneManagerEventTypeCustom) { push(p, 100 + (n)); return e.event == 77U; } \
    if(e.type == SceneManagerEventTypeBack) { push(p, 200 + (n)); return p->consume_back; } \
    push(p, 300 + (n)); return false; \
}
DEFINE_SCENE(0)
DEFINE_SCENE(1)
DEFINE_SCENE(2)
DEFINE_SCENE(3)
static const AppSceneOnEnterCallback enters[] = {enter_0, enter_1, enter_2, enter_3};
static const AppSceneOnExitCallback exits[] = {exit_0, exit_1, exit_2, exit_3};
static const AppSceneOnEventCallback events[] = {event_0, event_1, event_2, event_3};
static const SceneManagerHandlers handlers = {.on_enter_handlers=enters,.on_event_handlers=events,.on_exit_handlers=exits,.scene_num=4U};
static void expect(const Probe* p, const int* values, size_t n) { furi_check(p->count == n); for(size_t i=0;i<n;i++) furi_check(p->trace[i] == values[i]); }

int32_t host_scene_manager_state_probe(void* unused) {
    UNUSED(unused);
    Probe p = {.trace={0},.count=0U,.consume_back=true};
    SceneManager* m = scene_manager_alloc(&handlers, &p);
    for(uint32_t i=0;i<4U;i++) { scene_manager_set_scene_state(m,i,0xA0U+i); furi_check(scene_manager_get_scene_state(m,i)==0xA0U+i); }
    furi_check(!scene_manager_previous_scene(m));
    furi_check(!scene_manager_search_and_switch_to_previous_scene(m,0U));
    furi_check(!scene_manager_search_and_switch_to_another_scene(m,3U));
    scene_manager_next_scene(m,0U);
    scene_manager_next_scene(m,1U);
    scene_manager_next_scene(m,2U);
    scene_manager_set_scene_state(m,2U,0xBEEFU);
    furi_check(scene_manager_get_scene_state(m,2U)==0xBEEFU);
    furi_check(scene_manager_handle_custom_event(m,77U));
    scene_manager_handle_tick_event(m);
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m)==2U);
    p.consume_back=false;
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m)==1U);
    furi_check(scene_manager_get_scene_state(m,2U)==0xBEEFU);
    scene_manager_next_scene(m,2U);
    const uint32_t priority[] = {1U,0U};
    furi_check(scene_manager_has_previous_scene(m,0U));
    furi_check(scene_manager_has_previous_scene(m,1U));
    furi_check(scene_manager_search_and_switch_to_previous_scene_one_of(m,priority,2U));
    furi_check(scene_manager_get_current_scene(m)==1U);
    furi_check(!scene_manager_has_previous_scene(m,2U));
    furi_check(scene_manager_search_and_switch_to_previous_scene(m,0U));
    furi_check(scene_manager_get_current_scene(m)==0U);
    furi_check(!scene_manager_has_previous_scene(m,0U));
    scene_manager_next_scene(m,1U);
    scene_manager_next_scene(m,2U);
    furi_check(scene_manager_search_and_switch_to_another_scene(m,3U));
    furi_check(scene_manager_get_current_scene(m)==3U);
    furi_check(scene_manager_has_previous_scene(m,0U));
    furi_check(!scene_manager_has_previous_scene(m,1U));
    furi_check(!scene_manager_has_previous_scene(m,2U));
    scene_manager_stop(m);
    // stop runs on_exit but leaves the active stack entry, so current/event routing persist.
    furi_check(scene_manager_get_current_scene(m)==3U);
    furi_check(scene_manager_handle_custom_event(m,77U));
    scene_manager_stop(m);
    const int expected[] = {10,20,11,21,12,102,302,202,202,22,11,21,12,22,11,21,10,20,11,21,12,22,13,23,103,23};
    expect(&p, expected, sizeof(expected)/sizeof(expected[0]));
    scene_manager_free(m);
    furi_check(p.count == sizeof(expected)/sizeof(expected[0]));
    return 0;
}
'''
fam='''App(\n    appid="host_scene_manager_state_probe",\n    name="host_scene_manager_state_probe",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="host_scene_manager_state_probe",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
row={'seed':{'candidate_id':seed['candidate_id'],'task_family':seed['task_family'],'source_paths':seed['source_paths'],'sha256_hashes':seed['sha256_hashes'],'exact_answer_files':{'application.fam':fam,'main.c':code}},'split':'train'}
(root/'host_oracle_trial/scene_manager_support/probe_candidate.jsonl').write_text(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n')
