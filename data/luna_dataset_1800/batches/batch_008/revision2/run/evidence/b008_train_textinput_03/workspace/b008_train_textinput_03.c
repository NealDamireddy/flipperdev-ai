#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/text_input.h>
#include <string.h>

static void exit_on_back(void* context) {
    FuriThreadId* thread_id = context;
    furi_thread_flags_set(*thread_id, 1U);
}

static void display_until_back(View* view) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    FuriThreadId thread_id = furi_thread_get_current_id();
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    view_holder_set_back_callback(holder, exit_on_back, &thread_id);
    uint32_t flags = furi_thread_flags_wait(1U, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & 1U) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

typedef struct { uint8_t calls; } ResultContext;
typedef struct { char prefix; } ValidatorContext;
static void text_result(void* context) { ResultContext* state = context; state->calls++; }
int32_t b008_train_textinput_03_app(void* context) {
    UNUSED(context);
char first[8] = "first"; char second[10] = "second";
    ResultContext first_state = {0U}; ResultContext second_state = {0U};
    TextInput* input = text_input_alloc();
    text_input_set_result_callback(input, text_result, &first_state, first, sizeof(first), false);
    display_until_back(text_input_get_view(input));
    text_input_reset(input);
    text_input_set_header_text(input, "New label");
    text_input_set_result_callback(input, text_result, &second_state, second, sizeof(second), true);
    display_until_back(text_input_get_view(input));
    text_input_free(input);
    return 0;
}
