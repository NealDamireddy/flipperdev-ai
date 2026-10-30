#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/popup.h>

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
    uint32_t flags = furi_thread_flags_wait(1U | 2U, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (1U | 2U)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
}

typedef struct { FuriThreadId thread_id; uint8_t callbacks; } PopupResult;
static void popup_result(void* context) {
    PopupResult* state = context;
    state->callbacks++;
    uint32_t flags = furi_thread_flags_set(state->thread_id, 2U);
    furi_check((flags & FuriFlagError) == 0U);
}

int32_t b008_train_popup_01_app(void* context) {
    UNUSED(context);
PopupResult result = {.thread_id = furi_thread_get_current_id(), .callbacks = 0U};
    Popup* popup = popup_alloc();
    popup_set_header(popup, "Sync", 64U, 4U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Complete", 64U, 28U, AlignCenter, AlignTop);
    popup_set_context(popup, &result);
    popup_set_callback(popup, popup_result);
    popup_set_timeout(popup, 1500U);
    popup_enable_timeout(popup);
    display_until_back(popup_get_view(popup));
    popup_free(popup);
    return 0;
}
