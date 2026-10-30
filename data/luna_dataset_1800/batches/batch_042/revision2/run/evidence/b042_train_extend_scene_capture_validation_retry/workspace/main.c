#include <furi.h>
#include <applications/services/gui/scene_manager.h>

typedef struct {
    uint32_t entered[5];
    uint32_t exited[5];
    uint32_t state[5];
    uint32_t event_seen;
    uint32_t rejected_field;
    uint32_t validation_rejections;
    bool flag;
    SceneManager* manager;
} App;
static void enter_scene(void* context, uint32_t id) { ((App*)context)->entered[id]++; }
static void exit_scene(void* context, uint32_t id) { ((App*)context)->exited[id]++; }
static bool on_event(void* c, SceneManagerEvent e) {
    App* a = c;
    if(e.type == SceneManagerEventTypeCustom && e.event == 41U && scene_manager_get_current_scene(a->manager) == 1U) {
        scene_manager_next_scene(a->manager, 3U); return true;
    }
    if(e.type == SceneManagerEventTypeCustom && e.event == 42U && scene_manager_get_current_scene(a->manager) == 2U) {
        a->rejected_field = 2U; a->validation_rejections++;
        return scene_manager_search_and_switch_to_previous_scene(a->manager, 1U);
    }
    return false;
}
static void enter_0(void* c) { enter_scene(c, 0U); }
static void enter_1(void* c) { enter_scene(c, 1U); }
static void enter_2(void* c) { enter_scene(c, 2U); }
static void enter_3(void* c) { enter_scene(c, 3U); }
static void exit_0(void* c) { exit_scene(c, 0U); }
static void exit_1(void* c) { exit_scene(c, 1U); }
static void exit_2(void* c) { exit_scene(c, 2U); }
static void exit_3(void* c) { exit_scene(c, 3U); }
static const AppSceneOnEnterCallback enters[] = {enter_0,enter_1,enter_2,enter_3};
static const AppSceneOnEventCallback events[] = {on_event,on_event,on_event,on_event};
static const AppSceneOnExitCallback exits[] = {exit_0,exit_1,exit_2,exit_3};
static const SceneManagerHandlers handlers = {enters,events,exits,4};
int32_t b030_train_scene_capture_draft_restore_app(void* p) {
    UNUSED(p); App a = {0}; SceneManager* m = scene_manager_alloc(&handlers,&a); a.manager = m;
    scene_manager_set_scene_state(m,1,2U); scene_manager_next_scene(m,0); scene_manager_next_scene(m,1);
    scene_manager_set_scene_state(m,1,5U); scene_manager_next_scene(m,2);
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m) == 1U && scene_manager_get_scene_state(m,1) == 5U);
    furi_check(scene_manager_handle_custom_event(m,41U));
    furi_check(scene_manager_get_current_scene(m) == 3U && a.entered[3] == 1U);
    scene_manager_set_scene_state(m,1U,4U);scene_manager_next_scene(m,2U);
    furi_check(scene_manager_handle_custom_event(m,42U));
    furi_check(scene_manager_get_current_scene(m)==1U&&scene_manager_get_scene_state(m,1U)==4U);
    furi_check(a.validation_rejections==1U&&a.rejected_field==2U&&a.entered[3]==1U);
    scene_manager_free(m); return 0;
}
