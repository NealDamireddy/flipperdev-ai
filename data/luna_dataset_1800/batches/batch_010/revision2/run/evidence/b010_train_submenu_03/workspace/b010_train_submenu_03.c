#include <furi.h>
#include <gui/gui.h>
#include <gui/view_holder.h>
#include <gui/modules/submenu.h>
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

typedef struct { AppSignal signal; uint32_t profile; uint32_t operation; } ProfileState;
static void profile_action(void* context, uint32_t index) {
    ProfileState* state = context; state->profile = index;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
static void operation_action(void* context, uint32_t index) {
    ProfileState* state = context; state->operation = index;
    notify_app(state->signal.thread_id, APP_EVENT_CALLBACK);
}
int32_t b010_train_submenu_03_app(void* context) {
    UNUSED(context);
ProfileState state = {0}; state.signal.thread_id = furi_thread_get_current_id();
    Submenu* profiles = submenu_alloc(); submenu_set_header(profiles, "Profile");
    submenu_add_item(profiles, "Compact", 51U, profile_action, &state);
    submenu_add_item(profiles, "Archive", 52U, profile_action, &state);
    uint32_t flags = display_until_event(submenu_get_view(profiles), &state.signal.thread_id);
    submenu_free(profiles);
    if(flags & APP_EVENT_BACK) return 0;
    furi_check(state.profile == 51U || state.profile == 52U);
    Submenu* operations = submenu_alloc();
    submenu_set_header(operations, state.profile == 51U ? "Compact tasks" : "Archive tasks");
    submenu_add_item(operations, state.profile == 51U ? "Quick export" : "Verify archive", 61U, operation_action, &state);
    uint32_t next = display_until_event(submenu_get_view(operations), &state.signal.thread_id);
    submenu_free(operations);
    if(next & APP_EVENT_CALLBACK) furi_check(state.operation == 61U);
    return 0;
}
