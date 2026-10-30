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
#include <gui/modules/widget.h>
typedef struct{FuriThreadId thread;uint32_t choice;uint16_t rows,errors;}State;
static void button_cb(GuiButtonType t,InputType i,void*c){State*s=c;if(i!=InputTypeShort)return;s->choice=t==GuiButtonTypeLeft?1U:2U;signal_thread(s->thread,EV_DONE);}
int32_t b018_train_widget_01_app(void*context){UNUSED(context);State s={.thread=furi_thread_get_current_id(),.rows=37,.errors=2};Widget*w=widget_alloc();widget_add_string_multiline_element(w,64,12,AlignCenter,AlignCenter,FontPrimary,"Sync complete");widget_add_string_element(w,64,29,AlignCenter,AlignCenter,FontSecondary,"37 rows; 2 warnings");widget_add_button_element(w,GuiButtonTypeLeft,"Review",button_cb,&s);widget_add_button_element(w,GuiButtonTypeRight,"Dismiss",button_cb,&s);uint32_t e=show_until(widget_get_view(w),&s.thread);widget_free(w);if(e&EV_BACK||s.choice==2)return 0;furi_check(s.choice==1);w=widget_alloc();widget_add_string_element(w,64,12,AlignCenter,AlignCenter,FontPrimary,"Review summary");widget_add_text_box_element(w,4,25,120,35,AlignLeft,AlignTop,"37 rows processed\n2 warnings retained",false);show_until(widget_get_view(w),&s.thread);widget_free(w);return 0;}
