#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/byte_input.h>

static void exit_on_back(void* context) {
    FuriThreadId* thread_id = context;
    furi_thread_flags_set(*thread_id, 1U);
}

static void display_until_back(View* view) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    FuriThreadId thread_id = furi_thread_get_current_id();
    view_holder_set_back_callback(holder, exit_on_back, &thread_id);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    uint32_t flags = furi_thread_flags_wait(1U, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & 1U) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

typedef struct { uint8_t change_count; bool saved; } ByteEditContext;
static void bytes_saved(void* context) { ByteEditContext* state = context; state->saved = true; }
static void bytes_changed(void* context) { ByteEditContext* state = context; state->change_count++; }

int32_t b008_train_byteinput_02_app(void* context) {
    UNUSED(context);
uint8_t fields[3] = {1U, 0U, 5U};
    const uint8_t field_count = 3U;
    ByteEditContext state = {0U, false};
    furi_check(field_count <= sizeof(fields) / sizeof(fields[0]));
    ByteInput* input = byte_input_alloc();
    byte_input_set_result_callback(input, bytes_saved, bytes_changed, &state, fields, field_count);
    display_until_back(byte_input_get_view(input));
    byte_input_free(input);
    return 0;
}
