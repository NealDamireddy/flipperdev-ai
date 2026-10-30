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
typedef struct{FuriThreadId thread;uint8_t region,channel,old_region,old_channel;bool apply;} State;
static const char* regions[]={"North","World"};static const char* channels[]={"1","2","3","4"};
static void region_cb(VariableItem*i){State*s=variable_item_get_context(i);s->region=variable_item_get_current_value_index(i);variable_item_set_current_value_text(i,regions[s->region]);signal_thread(s->thread,EV_EDIT);}
static void channel_cb(VariableItem*i){State*s=variable_item_get_context(i);s->channel=variable_item_get_current_value_index(i);variable_item_set_current_value_text(i,channels[s->channel]);}
static void enter_cb(void*c,uint32_t n){UNUSED(n);State*s=c;s->apply=true;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_varitem_02_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id(),.region=0,.channel=3,.old_region=0,.old_channel=3};VariableItemList*l=variable_item_list_alloc();variable_item_list_set_header(l,"Channel plan");VariableItem*r=variable_item_list_add(l,"Region",2,region_cb,&s);VariableItem*c=variable_item_list_add(l,"Channel",4,channel_cb,&s);variable_item_set_current_value_index(r,s.region);variable_item_set_current_value_text(r,regions[s.region]);variable_item_set_current_value_index(c,s.channel);variable_item_set_current_value_text(c,channels[s.channel]);variable_item_list_set_enter_callback(l,enter_cb,&s);
 uint32_t e=show_until(variable_item_list_get_view(l),&s.thread);if(e&EV_EDIT){uint8_t count=s.region==0?4:2;if(s.channel>=count)s.channel=count-1;variable_item_set_values_count(c,count);variable_item_set_current_value_index(c,s.channel);variable_item_set_current_value_text(c,channels[s.channel]);e=show_until(variable_item_list_get_view(l),&s.thread);}if(e&EV_DONE&&s.apply){furi_check(s.channel<(s.region==0?4:2));s.old_region=s.region;s.old_channel=s.channel;}else{s.region=s.old_region;s.channel=s.old_channel;}variable_item_list_free(l);return 0;}
