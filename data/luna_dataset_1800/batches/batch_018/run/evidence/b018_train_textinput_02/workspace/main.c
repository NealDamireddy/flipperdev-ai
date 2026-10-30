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
#include <gui/modules/text_input.h>
#include <gui/modules/submenu.h>
#include <ctype.h>
typedef struct{FuriThreadId thread;char raw[9],normalized[9];bool ready,keep;}State;
static void result_cb(void*c){State*s=c;s->ready=true;signal_thread(s->thread,EV_DONE);}static void review_cb(void*c,uint32_t i){State*s=c;s->keep=i==5;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_textinput_02_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};TextInput*t=text_input_alloc();text_input_set_header_text(t,"8-digit node key");text_input_set_minimum_length(t,8);text_input_set_result_callback(t,result_cb,&s,s.raw,sizeof(s.raw),true);uint32_t e=show_until(text_input_get_view(t),&s.thread);text_input_free(t);if(e&EV_BACK)return 0;if(!s.ready||strlen(s.raw)!=8)return 0;for(size_t i=0;i<8;i++){if(!isxdigit((unsigned char)s.raw[i]))return 0;s.normalized[i]=(char)toupper((unsigned char)s.raw[i]);}s.normalized[8]='\0';Submenu*m=submenu_alloc();submenu_set_header(m,"Review key");submenu_add_item(m,"Use key",5,review_cb,&s);submenu_add_item(m,"Discard",6,review_cb,&s);e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(!(e&EV_BACK)&&s.keep)furi_check(strlen(s.normalized)==8);return 0;}
