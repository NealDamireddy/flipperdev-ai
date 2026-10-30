#include <furi.h>
#include <applications/services/gui/scene_manager.h>

typedef struct {
    uint32_t entered[5];
    uint32_t exited[5];
    uint32_t state[5];
    uint32_t event_seen;
    bool flag;
    SceneManager* manager;
} App;
static void enter_scene(void* context, uint32_t id) { ((App*)context)->entered[id]++; }
static void exit_scene(void* context, uint32_t id) { ((App*)context)->exited[id]++; }
static bool on_event(void*c,SceneManagerEvent e){UNUSED(c);UNUSED(e);return false;}
static void enter_0(void* c) { enter_scene(c, 0U); }
static void enter_1(void* c) { enter_scene(c, 1U); }
static void enter_2(void* c) { enter_scene(c, 2U); }
static void enter_3(void* c) { enter_scene(c, 3U); }
static void exit_0(void* c) { exit_scene(c, 0U); }
static void exit_1(void* c) { exit_scene(c, 1U); }
static void exit_2(void* c) { exit_scene(c, 2U); }
static void exit_3(void* c) { exit_scene(c, 3U); }
static const AppSceneOnEnterCallback enters[]={enter_0,enter_1,enter_2,enter_3};
static const AppSceneOnEventCallback events[]={on_event,on_event,on_event,on_event};
static const AppSceneOnExitCallback exits[]={exit_0,exit_1,exit_2,exit_3};
static const SceneManagerHandlers handlers={enters,events,exits,4};
int32_t b030_train_scene_recovery_priority_app(void*p){UNUSED(p);App a={0};SceneManager*m=scene_manager_alloc(&handlers,&a);
    scene_manager_set_scene_state(m,1,3U);scene_manager_next_scene(m,0);scene_manager_next_scene(m,1);scene_manager_next_scene(m,2);scene_manager_next_scene(m,3);
    const uint32_t wanted[]={1U,0U};furi_check(scene_manager_search_and_switch_to_previous_scene_one_of(m,wanted,2U));
    furi_check(scene_manager_get_current_scene(m)==1U&&scene_manager_get_scene_state(m,1)==3U);
    furi_check(!scene_manager_search_and_switch_to_previous_scene(m,2U));furi_check(scene_manager_get_current_scene(m)==1U);
    furi_check(a.exited[3]==1U&&a.entered[1]==2U);scene_manager_free(m);
    App fallback={0};SceneManager* fm=scene_manager_alloc(&handlers,&fallback);
    scene_manager_set_scene_state(fm,0U,41U);scene_manager_next_scene(fm,0U);scene_manager_next_scene(fm,2U);scene_manager_next_scene(fm,3U);
    furi_check(scene_manager_search_and_switch_to_previous_scene_one_of(fm,wanted,2U));
    furi_check(scene_manager_get_current_scene(fm)==0U&&scene_manager_get_scene_state(fm,0U)==41U);
    furi_check(fallback.entered[1]==0U&&fallback.exited[3]==1U&&!scene_manager_has_previous_scene(fm,2U));
    scene_manager_free(fm);return 0;}
