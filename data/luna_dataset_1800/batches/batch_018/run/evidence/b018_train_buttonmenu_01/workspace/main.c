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
#include <gui/modules/button_menu.h>
typedef struct{FuriThreadId thread;int32_t destination,format;}State;
static void dest_cb(void*c,int32_t id,InputType t){State*s=c;if(t!=InputTypeShort)return;s->destination=id;signal_thread(s->thread,EV_DONE);}static void fmt_cb(void*c,int32_t id,InputType t){State*s=c;if(t!=InputTypeShort)return;s->format=id;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_buttonmenu_01_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};ButtonMenu*m=button_menu_alloc();button_menu_set_header(m,"Export destination");button_menu_add_item(m,"Local",10,dest_cb,ButtonMenuItemTypeControl,&s);button_menu_add_item(m,"Radio",11,dest_cb,ButtonMenuItemTypeControl,&s);uint32_t e=show_until(button_menu_get_view(m),&s.thread);if(e&EV_BACK){button_menu_free(m);return 0;}furi_check(s.destination==10||s.destination==11);button_menu_reset(m);button_menu_set_header(m,s.destination==10?"Local format":"Radio format");button_menu_add_item(m,s.destination==10?"JSON":"Compact",s.destination==10?20:30,fmt_cb,ButtonMenuItemTypeControl,&s);button_menu_add_item(m,s.destination==10?"CSV":"Framed",s.destination==10?21:31,fmt_cb,ButtonMenuItemTypeControl,&s);e=show_until(button_menu_get_view(m),&s.thread);if(!(e&EV_BACK)){furi_check((s.destination==10&&(s.format==20||s.format==21))||(s.destination==11&&(s.format==30||s.format==31)));}button_menu_free(m);return 0;}
