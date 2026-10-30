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
static bool on_event(void* c,SceneManagerEvent e){App*a=c;uint32_t s=scene_manager_get_current_scene(a->manager);if(e.type!=SceneManagerEventTypeCustom)return false;
    if(s==1U && e.event==72U){a->event_seen=72U;scene_manager_next_scene(a->manager,2U);return true;}
    if(s==2U && e.event==90U){a->event_seen=90U;return true;} return false;}
static void enter_0(void* c) { enter_scene(c, 0U); }
static void enter_1(void* c) { enter_scene(c, 1U); }
static void enter_2(void* c) { enter_scene(c, 2U); }
static void exit_0(void* c) { exit_scene(c, 0U); }
static void exit_1(void* c) { exit_scene(c, 1U); }
static void exit_2(void* c) { exit_scene(c, 2U); }
static const AppSceneOnEnterCallback enters[]={enter_0,enter_1,enter_2};
static const AppSceneOnEventCallback events[]={on_event,on_event,on_event};
static const AppSceneOnExitCallback exits[]={exit_0,exit_1,exit_2};
static const SceneManagerHandlers handlers={enters,events,exits,3};
int32_t b030_train_scene_event_route_app(void*p){UNUSED(p);App a={0};SceneManager*m=scene_manager_alloc(&handlers,&a);a.manager=m;
    scene_manager_next_scene(m,0);scene_manager_next_scene(m,1);
    furi_check(!scene_manager_handle_custom_event(m,73U));
    furi_check(scene_manager_get_current_scene(m)==1U&&a.event_seen==0U);
    furi_check(scene_manager_handle_back_event(m));
    furi_check(scene_manager_get_current_scene(m)==0U&&a.event_seen==0U);
    scene_manager_next_scene(m,1U);
    furi_check(scene_manager_handle_custom_event(m,72U));
    furi_check(scene_manager_get_current_scene(m)==2U&&a.event_seen==72U);
    furi_check(scene_manager_handle_custom_event(m,90U));
    furi_check(a.event_seen==90U&&a.exited[1]==2U);
    scene_manager_free(m);return 0;}
