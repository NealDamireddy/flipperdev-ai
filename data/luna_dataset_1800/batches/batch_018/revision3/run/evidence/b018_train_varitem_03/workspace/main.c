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
#include <gui/modules/variable_item_list.h>
typedef struct{FuriThreadId thread;uint32_t sensor;uint8_t offset,direction;bool apply;}State;
static void sensor_cb(void*c,uint32_t i){State*s=c;s->sensor=i;signal_thread(s->thread,EV_DONE);}static const char* dirs[]={"Normal","Invert"};
static void offset_cb(VariableItem*i){State*s=variable_item_get_context(i);s->offset=variable_item_get_current_value_index(i);static const char*v[]={"-2","-1","0","1","2"};variable_item_set_current_value_text(i,v[s->offset]);}
static void dir_cb(VariableItem*i){State*s=variable_item_get_context(i);s->direction=variable_item_get_current_value_index(i);variable_item_set_current_value_text(i,dirs[s->direction]);}
static void enter_cb(void*c,uint32_t i){State*s=c;s->apply=i==0;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_varitem_03_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};Submenu*m=submenu_alloc();submenu_set_header(m,"Sensor");submenu_add_item(m,"Compass",1,sensor_cb,&s);submenu_add_item(m,"Accelerometer",2,sensor_cb,&s);uint32_t e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(e&EV_BACK)return 0;furi_check(s.sensor==1||s.sensor==2);
 VariableItemList*l=variable_item_list_alloc();variable_item_list_set_header(l,s.sensor==1?"Compass calibration":"Accel calibration");VariableItem*o=variable_item_list_add(l,"Offset",5,offset_cb,&s);VariableItem*d=variable_item_list_add(l,"Direction",2,dir_cb,&s);static const char*v[]={"-2","-1","0","1","2"};variable_item_set_current_value_index(o,2);variable_item_set_current_value_text(o,v[2]);variable_item_set_current_value_index(d,0);variable_item_set_current_value_text(d,dirs[0]);variable_item_list_set_enter_callback(l,enter_cb,&s);e=show_until(variable_item_list_get_view(l),&s.thread);if(e&EV_DONE&&s.apply)furi_check(s.offset<5&&s.direction<2);variable_item_list_free(l);return 0;}
