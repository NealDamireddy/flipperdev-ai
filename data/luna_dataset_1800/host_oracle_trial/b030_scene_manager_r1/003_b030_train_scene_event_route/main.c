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
static void on_enter(void* c,uint32_t id){enter_scene(c,id);} static void on_exit(void* c,uint32_t id){exit_scene(c,id);}
static bool on_event(void* c,SceneManagerEvent e){App*a=c;uint32_t s=a->state[4];if(e.type!=SceneManagerEventTypeCustom)return false;
    if(s==1U && e.event==72U){a->event_seen=72U;scene_manager_next_scene((SceneManager*)(uintptr_t)a->state[3],2U);return true;}
    if(s==2U && e.event==90U){a->event_seen=90U;return true;} return false;}
static const AppSceneOnEnterCallback enters[]={on_enter,on_enter,on_enter};
static const AppSceneOnEventCallback events[]={on_event,on_event,on_event};
static const AppSceneOnExitCallback exits[]={on_exit,on_exit,on_exit};
static const SceneManagerHandlers handlers={enters,events,exits,3};
int32_t b030_train_scene_event_route_app(void*p){UNUSED(p);App a={0};SceneManager*m=scene_manager_alloc(&handlers,&a);a.state[3]=(uint32_t)(uintptr_t)m;
    scene_manager_next_scene(m,0);scene_manager_next_scene(m,1);a.state[4]=1U;
    furi_check(!scene_manager_handle_custom_event(m,73U));furi_check(a.event_seen==0U);
    furi_check(scene_manager_handle_custom_event(m,72U));furi_check(scene_manager_get_current_scene(m)==2U&&a.event_seen==72U);
    a.state[4]=2U;furi_check(scene_manager_handle_custom_event(m,90U));furi_check(a.event_seen==90U&&a.exited[1]==1U);
    scene_manager_free(m);return 0;}
