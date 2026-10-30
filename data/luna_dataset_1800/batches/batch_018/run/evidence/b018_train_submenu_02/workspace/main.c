#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <stdint.h>
#include <string.h>

enum { EV_BACK = 1U, EV_DONE = 2U, EV_EDIT = 4U };
static void signal_thread(FuriThreadId id, uint32_t event) {
    uint32_t result = furi_thread_flags_set(id, event);
    furi_check((result & FuriFlagError) == 0U);
}
static void on_back(void* context) {
    signal_thread(*(FuriThreadId*)context, EV_BACK);
}
static uint32_t show_until(View* view, FuriThreadId* id) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    view_holder_set_back_callback(holder, on_back, id);
    uint32_t flags = furi_thread_flags_wait(EV_BACK | EV_DONE | EV_EDIT, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (EV_BACK | EV_DONE | EV_EDIT)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}
#include <gui/modules/submenu.h>
typedef struct{FuriThreadId thread;uint32_t action,detail,confirm;} State;
static void action_cb(void*c,uint32_t i){State*s=c;s->action=i;signal_thread(s->thread,EV_DONE);}
static void detail_cb(void*c,uint32_t i){State*s=c;s->detail=i;signal_thread(s->thread,EV_DONE);}
static void confirm_cb(void*c,uint32_t i){State*s=c;s->confirm=i;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_submenu_02_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};Submenu*m=submenu_alloc();submenu_set_header(m,"Maintenance");submenu_add_item(m,"Diagnostics",1,action_cb,&s);submenu_add_item(m,"Reset counters",2,action_cb,&s);submenu_add_lockable_item(m,"Calibrate",3,action_cb,&s,true,"Requires service mode");uint32_t e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(e&EV_BACK)return 0;
 if(s.action==1){m=submenu_alloc();submenu_set_header(m,"Diagnostic scope");submenu_add_item(m,"Inputs",10,detail_cb,&s);submenu_add_item(m,"Outputs",11,detail_cb,&s);e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(!(e&EV_BACK))furi_check(s.detail==10||s.detail==11);}
 else {furi_check(s.action==2);m=submenu_alloc();submenu_set_header(m,"Reset counters?");submenu_add_item(m,"Confirm reset",20,confirm_cb,&s);submenu_add_item(m,"Keep counters",21,confirm_cb,&s);e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(!(e&EV_BACK))furi_check(s.confirm==20||s.confirm==21);}
 return 0;}
