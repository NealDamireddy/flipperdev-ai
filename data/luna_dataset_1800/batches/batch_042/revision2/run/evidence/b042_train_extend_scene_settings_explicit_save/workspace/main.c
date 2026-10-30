#include <furi.h>
#include <applications/services/gui/scene_manager.h>

typedef struct {
    uint32_t entered[5];
    uint32_t exited[5];
    uint32_t state[5];
    uint32_t committed[5];
    uint32_t commit_count;
    uint32_t event_seen;
    bool flag;
    SceneManager* manager;
} App;
static void enter_scene(void* context, uint32_t id) { ((App*)context)->entered[id]++; }
static void exit_scene(void* context, uint32_t id) { ((App*)context)->exited[id]++; }
static bool on_event(void* c, SceneManagerEvent e) {
    App* a = c;
    if(e.type == SceneManagerEventTypeCustom && e.event == 73U && scene_manager_get_current_scene(a->manager)==1U && a->flag) {
        a->committed[1U]=a->state[1U];a->commit_count++;a->flag=false;scene_manager_next_scene(a->manager,2U);return true;
    }
    if(e.type == SceneManagerEventTypeBack && a->flag) { a->flag = false; return true; }
    return false;
}
static void enter_0(void* c) { enter_scene(c, 0U); }
static void enter_1(void* c) { enter_scene(c, 1U); }
static void enter_2(void* c) { enter_scene(c, 2U); }
static void exit_0(void* c) { exit_scene(c, 0U); }
static void exit_1(void* c) { exit_scene(c, 1U); }
static void exit_2(void* c) { exit_scene(c, 2U); }
static const AppSceneOnEnterCallback enters[] = {enter_0,enter_1,enter_2};
static const AppSceneOnEventCallback events[] = {on_event, on_event, on_event};
static const AppSceneOnExitCallback exits[] = {exit_0,exit_1,exit_2};
static const SceneManagerHandlers handlers = {enters, events, exits, 3};
int32_t b030_train_scene_dirty_back_guard_app(void* p) {
    UNUSED(p); App a = {0}; a.state[1] = 7; SceneManager* m = scene_manager_alloc(&handlers, &a); a.manager=m;
    scene_manager_next_scene(m, 0); scene_manager_next_scene(m, 1); a.flag = true;
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m) == 1 && !a.flag && a.state[1] == 7);
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m) == 0);
    furi_check(a.exited[1] == 1 && a.entered[0] == 2);
    scene_manager_next_scene(m,1U);a.state[1]=9U;a.flag=true;
    furi_check(scene_manager_handle_custom_event(m,73U));
    furi_check(scene_manager_get_current_scene(m)==2U&&a.committed[1]==9U&&a.commit_count==1U&&!a.flag);
    furi_check(scene_manager_handle_back_event(m)&&scene_manager_get_current_scene(m)==1U);
    a.state[1]=10U;a.flag=true;furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m)==1U&&!a.flag&&a.state[1]==10U&&a.committed[1]==9U);
    furi_check(scene_manager_handle_back_event(m)&&scene_manager_get_current_scene(m)==0U);
    scene_manager_free(m); return 0;
}
