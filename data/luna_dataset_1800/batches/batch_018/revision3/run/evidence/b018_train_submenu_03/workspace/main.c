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
typedef struct{FuriThreadId thread;uint32_t item,scope;InputType input;} State;
static void ext_cb(void*c,InputType t,uint32_t i){State*s=c;if(t!=InputTypeShort&&t!=InputTypeLong)return;s->input=t;s->item=i;signal_thread(s->thread,EV_DONE);}
static void scope_cb(void*c,uint32_t i){State*s=c;s->scope=i;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_submenu_03_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};Submenu*m=submenu_alloc();submenu_set_header(m,"Report action");submenu_add_item_ex(m,"Export health report",7,ext_cb,&s);uint32_t e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(e&EV_BACK)return 0;furi_check(s.item==7&&(s.input==InputTypeShort||s.input==InputTypeLong));if(s.input==InputTypeLong)return 0;
 m=submenu_alloc();submenu_set_header(m,"Report scope");submenu_add_item(m,"Current profile",31,scope_cb,&s);submenu_add_item(m,"All profiles",32,scope_cb,&s);e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(!(e&EV_BACK))furi_check(s.scope==31||s.scope==32);return 0;}
