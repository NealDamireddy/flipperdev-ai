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
typedef struct{FuriThreadId thread;char input[32];char host[24];uint16_t port;bool ready,commit;}State;
static bool valid_endpoint(const char*t){unsigned colons=0;const char*p=NULL;for(const char*q=t;*q;q++)if(*q==':'){colons++;p=q;}if(colons!=1||p==t||!p[1])return false;uint32_t n=0;for(const char*q=p+1;*q;q++){if(*q<'0'||*q>'9')return false;n=n*10U+(uint32_t)(*q-'0');if(n>6553U||(n==6553U&&(uint32_t)(*q-'0')>5U))return false;}return n>0;}
static void result_cb(void*c){State*s=c;s->ready=true;signal_thread(s->thread,EV_DONE);}
static void confirm_cb(void*c,uint32_t id){State*s=c;s->commit=id==9;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_textinput_01_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id()};TextInput*t=text_input_alloc();text_input_set_header_text(t,"Endpoint host:port");text_input_set_minimum_length(t,3);text_input_set_result_callback(t,result_cb,&s,s.input,sizeof(s.input),true);uint32_t e=show_until(text_input_get_view(t),&s.thread);if(e&EV_BACK){text_input_free(t);return 0;}if(!s.ready||!valid_endpoint(s.input)){text_input_free(t);return 0;}char*sep=NULL;for(char*p=s.input;*p;p++)if(*p==':')sep=p;size_t n=(size_t)(sep-s.input);furi_check(n<sizeof(s.host));memcpy(s.host,s.input,n);s.host[n]='\0';uint32_t port=0;for(char*p=sep+1;*p;p++)port=port*10U+(uint32_t)(*p-'0');s.port=(uint16_t)port;text_input_free(t);
 Submenu*m=submenu_alloc();submenu_set_header(m,"Save endpoint?");submenu_add_item(m,"Confirm",9,confirm_cb,&s);submenu_add_item(m,"Discard",10,confirm_cb,&s);e=show_until(submenu_get_view(m),&s.thread);submenu_free(m);if(!(e&EV_BACK)){if(s.commit)furi_check(s.port>0&&s.host[0]!='\0');}return 0;}
