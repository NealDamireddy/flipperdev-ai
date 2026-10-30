#include <furi.h>
#include <furi/core/record.h>
#include <furi/core/thread.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view.h>
#include <gui/view_holder.h>
#include <gui/view_stack.h>
#include <gui/modules/number_input.h>
#include <stdint.h>

#define EXIT_FLAG       (1U << 0)
#define ACTION_FLAG     (1U << 1)
#define REMOVE_FLAG     (1U << 2)
#define SWITCH_FLAG     (1U << 3)
#define RESTORE_FLAG    (1U << 4)
#define ANSWER_YES_FLAG (1U << 5)
#define ANSWER_NO_FLAG  (1U << 6)
#define DIGIT_FLAG      (1U << 7)
#define SAVED_FLAG      (1U << 8)

typedef enum {
    LayerPassive,
    LayerBaseAction,
    LayerModal,
    LayerDismissOnBack,
    LayerGuide,
    LayerQuickReference,
    LayerAsciiPrompt,
    LayerAsciiDigits,
} LayerMode;

typedef struct {
    const char* title;
    const char* subtitle;
} LayerModel;

typedef struct {
    FuriThreadId app_thread;
} AppSignals;

typedef struct {
    AppSignals* signals;
    View* view;
    LayerMode mode;
    uint32_t flag;
} Layer;

static void layer_draw(Canvas* canvas, void* model) {
    const LayerModel* state = model;
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 14, state->title);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 2, 29, state->subtitle);
}

static void layer_signal(Layer* layer, uint32_t flag) {
    (void)furi_thread_flags_set(layer->signals->app_thread, flag);
}

static bool layer_input(InputEvent* event, void* context) {
    Layer* layer = context;
    if(event->type != InputTypeShort) return false;

    if(layer->mode == LayerBaseAction) {
        if(event->key == InputKeyOk) {
            layer_signal(layer, layer->flag);
            return true;
        }
        return false;
    }
    if(layer->mode == LayerModal) {
        if(event->key == InputKeyBack) {
            layer_signal(layer, layer->flag);
        }
        return true;
    }
    if(layer->mode == LayerDismissOnBack) {
        if(event->key == InputKeyBack) {
            layer_signal(layer, layer->flag);
            return true;
        }
        return false;
    }
    if(layer->mode == LayerGuide) {
        if(event->key == InputKeyOk) {
            layer_signal(layer, layer->flag);
            return true;
        }
        if(event->key == InputKeyBack) {
            layer_signal(layer, REMOVE_FLAG);
            return true;
        }
        return false;
    }
    if(layer->mode == LayerQuickReference) {
        if(event->key == InputKeyBack) {
            layer_signal(layer, layer->flag);
            return true;
        }
        return true;
    }
    return false;
}

static bool layer_ascii(AsciiEvent* event, void* context) {
    Layer* layer = context;
    if(layer->mode == LayerAsciiPrompt) {
        if(event->value == 'y' || event->value == 'Y') {
            layer_signal(layer, ANSWER_YES_FLAG);
            return true;
        }
        if(event->value == 'n' || event->value == 'N') {
            layer_signal(layer, ANSWER_NO_FLAG);
            return true;
        }
        return false;
    }
    if(layer->mode == LayerAsciiDigits && event->value >= '0' && event->value <= '9') {
        layer_signal(layer, DIGIT_FLAG);
        return true;
    }
    return false;
}

static void layer_init(
    Layer* layer,
    AppSignals* signals,
    LayerMode mode,
    uint32_t flag,
    const char* title,
    const char* subtitle) {
    layer->signals = signals;
    layer->mode = mode;
    layer->flag = flag;
    layer->view = view_alloc();
    view_allocate_model(layer->view, ViewModelTypeLockFree, sizeof(LayerModel));
    LayerModel* model = view_get_model(layer->view);
    model->title = title;
    model->subtitle = subtitle;
    view_commit_model(layer->view, false);
    view_set_draw_callback(layer->view, layer_draw);
    view_set_input_callback(layer->view, layer_input);
    view_set_ascii_callback(layer->view, layer_ascii);
    view_set_context(layer->view, layer);
}

static void holder_back(void* context) {
    AppSignals* signals = context;
    (void)furi_thread_flags_set(signals->app_thread, EXIT_FLAG);
}

static uint32_t wait_for_event(uint32_t mask) {
    const uint32_t flags = furi_thread_flags_wait(mask, FuriFlagWaitAny, FuriWaitForever);
    return ((flags & FuriFlagError) == 0U) ? flags : EXIT_FLAG;
}

static void attach_stack(ViewHolder* holder, Gui* gui, ViewStack* stack) {
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view_stack_get_view(stack));
}

typedef struct {
    AppSignals signals;
    volatile int32_t saved_value;
    volatile bool saved;
} NumberContext;

static void number_saved(void* context, int32_t value) {
    NumberContext* state = context;
    state->saved_value = value;
    state->saved = true;
    (void)furi_thread_flags_set(state->signals.app_thread, SAVED_FLAG);
}

int32_t b035_train_stack_02_app(void* context) {
    UNUSED(context);
    NumberContext state = {.signals.app_thread = furi_thread_get_current_id(), .saved = false};
    NumberInput* number = number_input_alloc();
    number_input_set_result_callback(number, number_saved, &state, 12, 0, 31);
    number_input_set_header_text(number, "RETRY COUNT");
    Layer help;
    layer_init(&help, &state.signals, LayerDismissOnBack, REMOVE_FLAG,
               "RANGE 0 TO 31", "Arrows and OK pass through");

    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, holder_back, &state.signals);
    ViewStack* stack = view_stack_alloc();
    View* children[] = {number_input_get_view(number), help.view};
    bool active[] = {true, true};
    view_stack_add_view(stack, children[0]);
    view_stack_add_view(stack, children[1]);
    attach_stack(holder, gui, stack);

    bool done = false;
    while(!done) {
        uint32_t flags = wait_for_event(EXIT_FLAG | SAVED_FLAG | REMOVE_FLAG);
        if(flags & REMOVE_FLAG) {
            view_stack_remove_view(stack, help.view);
            active[1] = false;
            FURI_LOG_I("StackPass", "Help dismissed; NumberInput remains active");
        }
        if(flags & SAVED_FLAG) {
            FURI_LOG_I("StackPass", "Saved retry count %ld", (long)state.saved_value);
        }
        if(flags & EXIT_FLAG) done = true;
    }

    view_holder_set_view(holder, NULL);
    for(size_t i = 0; i < 2; ++i) if(active[i]) view_stack_remove_view(stack, children[i]);
    view_stack_free(stack);
    view_free(help.view);
    number_input_free(number);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return state.saved ? 0 : 1;
}
