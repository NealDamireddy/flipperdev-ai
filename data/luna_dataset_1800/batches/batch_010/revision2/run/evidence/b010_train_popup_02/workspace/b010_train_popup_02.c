#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/popup.h>
#include <stdint.h>

enum { APP_EVENT_BACK = 1U, APP_EVENT_CALLBACK = 2U };
typedef struct { FuriThreadId thread_id; } AppSignal;

static void notify_app(FuriThreadId thread_id, uint32_t event) {
    uint32_t result = furi_thread_flags_set(thread_id, event);
    furi_check((result & FuriFlagError) == 0U);
}

static void back_callback(void* context) {
    FuriThreadId* thread_id = context;
    notify_app(*thread_id, APP_EVENT_BACK);
}

static uint32_t display_until_event(View* view, FuriThreadId* thread_id) {
    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view);
    view_holder_set_back_callback(holder, back_callback, thread_id);
    uint32_t flags = furi_thread_flags_wait(
        APP_EVENT_BACK | APP_EVENT_CALLBACK, FuriFlagWaitAny, FuriWaitForever);
    furi_check((flags & FuriFlagError) == 0U);
    furi_check((flags & (APP_EVENT_BACK | APP_EVENT_CALLBACK)) != 0U);
    view_holder_set_view(holder, NULL);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return flags;
}

typedef struct { AppSignal signal; uint8_t closed_count; } NoticeState;
static void notice_closed(void* context) { NoticeState* state = context; state->closed_count++; notify_app(state->signal.thread_id, APP_EVENT_CALLBACK); }
int32_t b010_train_popup_02_app(void* context) {
    UNUSED(context);
NoticeState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Popup* popup = popup_alloc(); popup_set_text(popup, "Scanning", 64U, 24U, AlignCenter, AlignCenter);
    popup_set_context(popup, &state); popup_set_callback(popup, notice_closed); popup_set_timeout(popup, 900U); popup_enable_timeout(popup);
    uint32_t flags = display_until_event(popup_get_view(popup), &state.signal.thread_id);
    if(flags & APP_EVENT_BACK) { popup_free(popup); return 0; }
    furi_check(state.closed_count == 1U); popup_reset(popup);
    popup_set_header(popup, "Index", 64U, 4U, AlignCenter, AlignBottom);
    popup_set_text(popup, "Ready", 64U, 26U, AlignCenter, AlignTop);
    popup_set_context(popup, &state); popup_set_callback(popup, notice_closed); popup_disable_timeout(popup);
    flags = display_until_event(popup_get_view(popup), &state.signal.thread_id);
    if(flags & APP_EVENT_CALLBACK) furi_check(state.closed_count == 2U);
    popup_free(popup);
    return 0;
}
