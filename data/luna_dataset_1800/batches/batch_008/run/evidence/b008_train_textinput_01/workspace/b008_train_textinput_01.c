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
    furi_check((flags & 1U) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

typedef struct { uint8_t calls; } ResultContext;
typedef struct { char prefix; } ValidatorContext;
static void text_result(void* context) { ResultContext* state = context; state->calls++; }
static bool validate_code(const char* text, FuriString* error, void* context) {
    ValidatorContext* state = context;
    bool valid = strlen(text) == 4U && text[0] == state->prefix && text[1] >= 'A' && text[1] <= 'Z' && text[2] >= 'A' && text[2] <= 'Z' && text[3] >= 'A' && text[3] <= 'Z';
    if(!valid) furi_string_set_str(error, "Use four uppercase letters");
    return valid;
}

int32_t b008_train_textinput_01_app(void* context) {
    UNUSED(context);
char result[12] = "";
    ResultContext state = {0U};
    TextInput* input = text_input_alloc();
    text_input_set_header_text(input, "Profile name");
    text_input_set_minimum_length(input, 3U);
    text_input_set_result_callback(input, text_result, &state, result, sizeof(result), true);
    furi_check(sizeof(result) - 1U == 11U);
    display_until_back(text_input_get_view(input));
    text_input_free(input);
    return 0;
}
