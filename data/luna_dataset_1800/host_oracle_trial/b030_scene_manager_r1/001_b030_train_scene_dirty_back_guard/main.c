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
    if(e.type == SceneManagerEventTypeBack && a->flag) { a->flag = false; return true; }
    return false;
}
static const AppSceneOnEnterCallback enters[] = {on_enter, on_enter, on_enter};
static const AppSceneOnEventCallback events[] = {on_event, on_event, on_event};
static const AppSceneOnExitCallback exits[] = {on_exit, on_exit, on_exit};
static const SceneManagerHandlers handlers = {enters, events, exits, 3};
int32_t b030_train_scene_dirty_back_guard_app(void* p) {
    UNUSED(p); App a = {0}; a.state[1] = 7; SceneManager* m = scene_manager_alloc(&handlers, &a);
    scene_manager_next_scene(m, 0); scene_manager_next_scene(m, 1); a.flag = true;
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m) == 1 && !a.flag && a.state[1] == 7);
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m) == 0);
    furi_check(a.exited[1] == 1 && a.entered[0] == 1);
    scene_manager_free(m); return 0;
}
