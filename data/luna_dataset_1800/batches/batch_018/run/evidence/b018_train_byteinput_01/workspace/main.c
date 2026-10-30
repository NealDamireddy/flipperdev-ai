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
#include <gui/modules/byte_input.h>
typedef struct{FuriThreadId thread;uint8_t original[3],draft[3];bool dirty,saved;}State;
static void changed(void*c){((State*)c)->dirty=true;}static void save_cb(void*c){State*s=c;s->saved=true;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_byteinput_01_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id(),.original={0xA7,1,4},.draft={0xA7,1,4}};ByteInput*b=byte_input_alloc();byte_input_set_header_text(b,"Route: magic/version/id");byte_input_set_result_callback(b,save_cb,changed,&s,s.draft,3);uint32_t e=show_until(byte_input_get_view(b),&s.thread);/* callback and back are distinct workflow outcomes */
 if(e&EV_BACK)memcpy(s.draft,s.original,3);else if(e&EV_DONE&&s.saved){furi_check(s.draft[0]==0xA7);furi_check(s.draft[1]==1);furi_check(s.draft[2]<16);memcpy(s.original,s.draft,3);}byte_input_free(b);return 0;}
