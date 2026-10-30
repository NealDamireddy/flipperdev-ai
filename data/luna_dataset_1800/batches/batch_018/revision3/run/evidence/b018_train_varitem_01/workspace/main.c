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
#include <gui/modules/variable_item_list.h>
typedef struct{FuriThreadId thread;uint8_t mode,size;bool apply;} State;
static const char* modes[]={"Serial","Packet"};static const char* sizes[]={"64","128","256"};
static void mode_cb(VariableItem*i){State*s=variable_item_get_context(i);s->mode=variable_item_get_current_value_index(i);variable_item_set_current_value_text(i,modes[s->mode]);signal_thread(s->thread,EV_EDIT);}
static void size_cb(VariableItem*i){State*s=variable_item_get_context(i);s->size=variable_item_get_current_value_index(i);variable_item_set_current_value_text(i,sizes[s->size]);}
static void enter_cb(void*c,uint32_t index){UNUSED(index);State*s=c;s->apply=true;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_varitem_01_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id(),.mode=0,.size=1};VariableItemList*l=variable_item_list_alloc();variable_item_list_set_header(l,"Link settings");VariableItem*m=variable_item_list_add(l,"Transport",2,mode_cb,&s);VariableItem*z=variable_item_list_add(l,"Frame bytes",3,size_cb,&s);variable_item_set_current_value_index(m,s.mode);variable_item_set_current_value_text(m,modes[s.mode]);variable_item_set_current_value_index(z,s.size);variable_item_set_current_value_text(z,sizes[s.size]);variable_item_set_locked(z,true,"Packet mode only");variable_item_list_set_enter_callback(l,enter_cb,&s);
 uint32_t e=show_until(variable_item_list_get_view(l),&s.thread);if(e&EV_BACK){variable_item_list_free(l);return 0;}if(e&EV_EDIT){variable_item_set_locked(z,s.mode==0,"Packet mode only");e=show_until(variable_item_list_get_view(l),&s.thread);}if(e&EV_BACK){variable_item_list_free(l);return 0;}if(e&EV_DONE&&s.apply){furi_check(s.mode<2&&s.size<3);}variable_item_list_free(l);return 0;}
