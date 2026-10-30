#include <furi.h>
#include <furi/core/record.h>
#include <furi/core/thread.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view.h>
#include <gui/view_holder.h>
#include <gui/view_stack.h>
#include <stdint.h>

#define EXIT_FLAG       (1U << 0)
#define ANSWER_YES_FLAG (1U << 1)
#define ANSWER_NO_FLAG  (1U << 2)
#define QUERY_CAPACITY  8U

typedef enum { LayerAsciiPrompt, LayerAsciiFilter } LayerMode;

typedef struct {
    const char* title;
    const char* subtitle;
    bool filter_view;
    char query[QUERY_CAPACITY + 1U];
} LayerModel;

typedef struct {
    FuriThreadId app_thread;
} AppSignals;

typedef struct {
    AppSignals* signals;
    View* view;
    LayerMode mode;
} Layer;

static const char* const serial_records[] = {"AX-1042", "BR-2088", "AX-7710"};

static size_t query_length(const char* query) {
    size_t length = 0;
    while(length < QUERY_CAPACITY && query[length] != '\0') ++length;
    return length;
}

static bool contains_text(const char* text, const char* query) {
    const size_t query_size = query_length(query);
    if(query_size == 0U) return true;
    for(size_t start = 0; text[start] != '\0'; ++start) {
        size_t offset = 0;
        while(offset < query_size && text[start + offset] != '\0' && text[start + offset] == query[offset]) ++offset;
        if(offset == query_size) return true;
    }
    return false;
}

static void filter_draw(Canvas* canvas, const LayerModel* model) {
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 12, model->title);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 2, 24, "Serial contains:");
    canvas_draw_str(canvas, 76, 24, query_length(model->query) ? model->query : "(all)");

    size_t matches = 0;
    for(size_t i = 0; i < sizeof(serial_records) / sizeof(serial_records[0]); ++i) {
        if(contains_text(serial_records[i], model->query)) {
            canvas_draw_str(canvas, 2, (uint8_t)(38U + 11U * matches), serial_records[i]);
            ++matches;
        }
    }
    if(matches == 0U) canvas_draw_str(canvas, 2, 42, "No matching records");
    canvas_draw_str(canvas, 66, 62, "Back: erase / exit");
}

static void layer_draw(Canvas* canvas, void* raw_model) {
    const LayerModel* model = raw_model;
    if(model->filter_view) {
        filter_draw(canvas, model);
        return;
    }
    canvas_clear(canvas);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str(canvas, 2, 14, model->title);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str(canvas, 2, 29, model->subtitle);
}

static void post_flag(Layer* layer, uint32_t flag) {
    (void)furi_thread_flags_set(layer->signals->app_thread, flag);
}

static bool layer_input(InputEvent* event, void* context) {
    Layer* layer = context;
    if(event->type != InputTypeShort || layer->mode != LayerAsciiFilter || event->key != InputKeyBack) {
        return false;
    }
    LayerModel* model = view_get_model(layer->view);
    if(query_length(model->query) != 0U) {
        model->query[0] = '\0';
        view_commit_model(layer->view, true);
        return true;
    }
    /* With an empty query let ViewHolder invoke its Back callback to exit. */
    view_commit_model(layer->view, false);
    return false;
}

static bool layer_ascii(AsciiEvent* event, void* context) {
    Layer* layer = context;
    if(layer->mode == LayerAsciiPrompt) {
        if(event->value == 'y' || event->value == 'Y') {
            post_flag(layer, ANSWER_YES_FLAG);
            return true;
        }
        if(event->value == 'n' || event->value == 'N') {
            post_flag(layer, ANSWER_NO_FLAG);
            return true;
        }
        return false;
    }

    LayerModel* model = view_get_model(layer->view);
    size_t length = query_length(model->query);
    bool consumed = false;
    bool changed = false;
    if(event->value >= '0' && event->value <= '9') {
        consumed = true;
        if(length < QUERY_CAPACITY) {
            model->query[length] = (char)event->value;
            model->query[length + 1U] = '\0';
            changed = true;
        }
    } else if((event->value == '\b' || event->value == 0x7FU) && length != 0U) {
        model->query[length - 1U] = '\0';
        consumed = true;
        changed = true;
    }
    view_commit_model(layer->view, changed);
    return consumed;
}

static void layer_init(
    Layer* layer,
    AppSignals* signals,
    LayerMode mode,
    const char* title,
    const char* subtitle) {
    layer->signals = signals;
    layer->mode = mode;
    layer->view = view_alloc();
    view_allocate_model(layer->view, ViewModelTypeLocking, sizeof(LayerModel));
    LayerModel* model = view_get_model(layer->view);
    model->title = title;
    model->subtitle = subtitle;
    model->filter_view = mode == LayerAsciiFilter;
    model->query[0] = '\0';
    if(model->filter_view) {
        model->query[0] = '1';
        model->query[1] = '0';
        model->query[2] = '\0';
    }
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

static uint32_t wait_for_event(void) {
    const uint32_t mask = EXIT_FLAG | ANSWER_YES_FLAG | ANSWER_NO_FLAG;
    const uint32_t flags = furi_thread_flags_wait(mask, FuriFlagWaitAny, FuriWaitForever);
    return ((flags & FuriFlagError) == 0U) ? flags : EXIT_FLAG;
}

int32_t b035_train_stack_04_app(void* context) {
    UNUSED(context);
    AppSignals signals = {.app_thread = furi_thread_get_current_id()};
    Layer filter, prompt;
    layer_init(&filter, &signals, LayerAsciiFilter, "SERIAL SEARCH", "Synthetic local records");
    layer_init(&prompt, &signals, LayerAsciiPrompt, "CLEAR FILTER?", "Y clears; N keeps digits");

    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, holder_back, &signals);
    ViewStack* stack = view_stack_alloc();
    bool filter_active = true;
    bool prompt_active = true;
    view_stack_add_view(stack, filter.view);
    view_stack_add_view(stack, prompt.view);
    view_holder_attach_to_gui(holder, gui);
    view_holder_set_view(holder, view_stack_get_view(stack));

    bool done = false;
    while(!done) {
        const uint32_t flags = wait_for_event();
        if(flags & (ANSWER_YES_FLAG | ANSWER_NO_FLAG)) {
            if((flags & ANSWER_YES_FLAG) != 0U) {
                LayerModel* model = view_get_model(filter.view);
                model->query[0] = '\0';
                view_commit_model(filter.view, true);
            }
            if(prompt_active) {
                view_stack_remove_view(stack, prompt.view);
                prompt_active = false;
            }
        }
        if(flags & EXIT_FLAG) done = true;
    }

    view_holder_set_view(holder, NULL);
    if(prompt_active) view_stack_remove_view(stack, prompt.view);
    if(filter_active) view_stack_remove_view(stack, filter.view);
    view_stack_free(stack);
    view_free(prompt.view);
    view_free(filter.view);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return 0;
}
