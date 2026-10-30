#include <furi.h>
#include <applications/services/gui/scene_manager.h>

typedef struct {
    uint32_t entered[5];
    uint32_t exited[5];
    uint32_t state[5];
    uint32_t event_seen;
    bool flag;
} App;
static void enter_scene(void* context, uint32_t id) { ((App*)context)->entered[id]++; }
static void exit_scene(void* context, uint32_t id) { ((App*)context)->exited[id]++; }
static void on_enter(void* c, uint32_t id) { enter_scene(c, id); }
static void on_exit(void* c, uint32_t id) { exit_scene(c, id); }
static bool on_event(void* c, SceneManagerEvent e) {
    App* a = c;
    if(e.type == SceneManagerEventTypeCustom && e.event == 41U && scene_manager_get_current_scene((SceneManager*)a->state[4]) == 1U) {
        scene_manager_next_scene((SceneManager*)a->state[4], 3U); return true;
    }
    return false;
}
static const AppSceneOnEnterCallback enters[] = {on_enter,on_enter,on_enter,on_enter};
static const AppSceneOnEventCallback events[] = {on_event,on_event,on_event,on_event};
static const AppSceneOnExitCallback exits[] = {on_exit,on_exit,on_exit,on_exit};
static const SceneManagerHandlers handlers = {enters,events,exits,4};
int32_t b030_train_scene_capture_draft_restore_app(void* p) {
    UNUSED(p); App a = {0}; SceneManager* m = scene_manager_alloc(&handlers,&a); a.state[4] = (uint32_t)(uintptr_t)m;
    scene_manager_set_scene_state(m,1,2U); scene_manager_next_scene(m,0); scene_manager_next_scene(m,1);
    scene_manager_set_scene_state(m,1,5U); scene_manager_next_scene(m,2);
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m) == 1U && scene_manager_get_scene_state(m,1) == 5U);
    furi_check(scene_manager_handle_custom_event(m,41U));
    furi_check(scene_manager_get_current_scene(m) == 3U && a.entered[3] == 1U);
    scene_manager_free(m); return 0;
}
