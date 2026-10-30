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
    view_holder_set_back_callback(holder, on_back, id);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    uint32_t flags = furi_thread_flags_wait(EV_BACK | EV_DONE | EV_EDIT, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (EV_BACK | EV_DONE | EV_EDIT)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}
#include <gui/modules/button_menu.h>
typedef struct{FuriThreadId thread;int32_t action;uint8_t attempts;bool confirmed;}State;
static void action_cb(void*c,int32_t id,InputType t){State*s=c;if(t!=InputTypeShort)return;s->action=id;signal_thread(s->thread,EV_DONE);}static void confirm_cb(void*c,int32_t id,InputType t){State*s=c;if(t!=InputTypeShort)return;s->confirmed=id==9;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_buttonmenu_02_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};ButtonMenu*m=button_menu_alloc();while(s.attempts<3){button_menu_reset(m);button_menu_set_header(m,s.attempts==0?"Transfer ready":"Transfer retry");button_menu_add_item(m,"Retry",1,action_cb,ButtonMenuItemTypeControl,&s);button_menu_add_item(m,"Continue",2,action_cb,ButtonMenuItemTypeControl,&s);button_menu_add_item(m,"Abort",3,action_cb,ButtonMenuItemTypeControl,&s);uint32_t e=show_until(button_menu_get_view(m),&s.thread);if(e&EV_BACK||s.action==3)break;if(s.action==1){s.attempts++;continue;}furi_check(s.action==2);button_menu_reset(m);button_menu_set_header(m,"Continue transfer?");button_menu_add_item(m,"Confirm",9,confirm_cb,ButtonMenuItemTypeControl,&s);button_menu_add_item(m,"Cancel",10,confirm_cb,ButtonMenuItemTypeControl,&s);e=show_until(button_menu_get_view(m),&s.thread);if(e&EV_BACK||!s.confirmed)break;break;}button_menu_free(m);return 0;}
