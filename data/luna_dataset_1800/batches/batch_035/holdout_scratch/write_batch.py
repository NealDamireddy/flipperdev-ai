import json, pathlib, hashlib
root=pathlib.Path('data/luna_dataset_1800')
out=root/'batches/batch_035'
manifest={}
for line in open('data/corpus/manifest.jsonl'):
 d=json.loads(line); manifest[d['source_path']]=d
base_paths=[
 'applications/services/gui/view_stack.h','applications/services/gui/view_stack.c',
 'applications/services/gui/view.h','applications/services/gui/view.c',
 'applications/services/gui/view_holder.h','applications/services/gui/view_holder.c',
 'applications/services/gui/gui.h','applications/services/gui/gui.c',
 'applications/services/gui/canvas.h','furi/core/record.h','furi/core/record.c',
 'furi/core/thread.h','furi/core/thread.c']
number_paths=['applications/services/gui/modules/number_input.h','applications/services/gui/modules/number_input.c']
common=r'''#include <furi.h>
#include <furi/core/record.h>
#include <furi/core/thread.h>
#include <gui/gui.h>
#include <gui/canvas.h>
#include <gui/view.h>
#include <gui/view_holder.h>
#include <gui/view_stack.h>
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
'''
cleanup=''

def fam(appid, entry):
 return f'''App(\n    appid="{appid}",\n    name="{appid} ViewStack Workflow",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{entry}",\n    stack_size=4096,\n    fap_category="Examples",\n)\n'''

cases=[]
# Modal input interception
appid='b035_train_stack_01'; entry=appid+'_app'
code=common+cleanup+r'''
int32_t b035_train_stack_01_app(void* context) {
    UNUSED(context);
    AppSignals signals = {.app_thread = furi_thread_get_current_id()};
    Layer page, confirm;
    layer_init(&page, &signals, LayerBaseAction, ACTION_FLAG, "ORDER EDITOR", "OK applies after dialog closes");
    layer_init(&confirm, &signals, LayerModal, REMOVE_FLAG, "DISCARD DRAFT?", "OK stays blocked; Back closes");

    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, holder_back, &signals);
    ViewStack* stack = view_stack_alloc();
    View* children[] = {page.view, confirm.view};
    bool active[] = {true, true};
    view_stack_add_view(stack, page.view);
    view_stack_add_view(stack, confirm.view);
    attach_stack(holder, gui, stack);

    bool done = false;
    bool action_seen = false;
    while(!done) {
        uint32_t flags = wait_for_event(EXIT_FLAG | ACTION_FLAG | REMOVE_FLAG);
        if(flags & REMOVE_FLAG) {
            view_stack_remove_view(stack, confirm.view);
            active[1] = false;
            FURI_LOG_I("StackModal", "Modal removed; editor now receives input");
        }
        if(flags & ACTION_FLAG) {
            action_seen = true;
            FURI_LOG_I("StackModal", "Underlying editor received OK");
        }
        if(flags & EXIT_FLAG) done = true;
    }
    FURI_LOG_I("StackModal", "Editor action observed: %u", action_seen ? 1U : 0U);
    view_holder_set_view(holder, NULL);
    for(size_t i = 0; i < 2; ++i) if(active[i]) view_stack_remove_view(stack, children[i]);
    view_stack_free(stack);
    view_free(page.view);
    view_free(confirm.view);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return 0;
}
'''
cases.append((appid,entry,code,
'''Build a two-layer draft editor with a modal discard confirmation. The base editor signals when it receives OK. The top confirmation consumes every short key, including OK, and requests its own removal only on Back. The app thread must remove that view after the callback returns; only then may a later OK reach the editor. Keep both child Views out of ViewHolder and attach only view_stack_get_view(stack). Detach the stack root, remove remaining children, then free each child and the stack in safe order. The app should log whether the editor action occurred after the modal was removed.''',
'''Unlike ordinary Back navigation, this checks that the top layer blocks all input while present and that a deferred removal restores lower-layer input routing. It exercises top-down consumption and callback-safe structural mutation.'''))
# NumberInput pass-through overlay
appid='b035_train_stack_02'; entry=appid+'_app'
code=common.replace('#include <gui/view_stack.h>','#include <gui/view_stack.h>\n#include <gui/modules/number_input.h>')+r'''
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
'''
cases.append((appid,entry,code,
'''Compose the real NumberInput module underneath a small help layer. The help layer handles only Back and returns false for arrow, OK, and other input so NumberInput continues to edit the retry count. Its Back callback posts a flag; the app thread removes the help child after the stack callback returns. Keep NumberInput as a ViewStack child, never attach it directly to ViewHolder, install its result callback and bounds (current 12, 0..31) before attachment, and keep callback context alive until the root is detached and children are released. After help closes, allow Save and log the committed value; Back then ends the app.''',
'''This distinguishes selective pass-through from modal capture and composes a registered train GUI module as a stack child. It validates that removing a top overlay leaves the editor child installed and that callback contexts survive the full view lifetime.'''))
# temporary guide / quick reference swap
appid='b035_train_stack_03'; entry=appid+'_app'
code=common+cleanup+r'''
int32_t b035_train_stack_03_app(void* context) {
    UNUSED(context);
    AppSignals signals = {.app_thread = furi_thread_get_current_id()};
    Layer page, settings, guide, quick;
    layer_init(&page, &signals, LayerPassive, 0, "DEVICE PROFILE", "Base page remains mounted");
    layer_init(&settings, &signals, LayerPassive, 0, "EDIT PROFILE", "Retained beneath help");
    layer_init(&guide, &signals, LayerGuide, SWITCH_FLAG, "HELP OVERLAY", "OK opens quick reference; Back closes");
    layer_init(&quick, &signals, LayerQuickReference, RESTORE_FLAG, "QUICK REFERENCE", "Back restores help overlay");

    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, holder_back, &signals);
    ViewStack* stack = view_stack_alloc();
    View* children[] = {page.view, settings.view, guide.view, quick.view};
    bool active[] = {true, true, true, false};
    view_stack_add_view(stack, page.view);
    view_stack_add_view(stack, settings.view);
    view_stack_add_view(stack, guide.view);
    attach_stack(holder, gui, stack);

    bool done = false;
    while(!done) {
        uint32_t flags = wait_for_event(EXIT_FLAG | SWITCH_FLAG | RESTORE_FLAG | REMOVE_FLAG);
        if(flags & SWITCH_FLAG) {
            view_stack_remove_view(stack, guide.view);
            active[2] = false;
            view_stack_add_view(stack, quick.view);
            active[3] = true;
            FURI_LOG_I("StackRestore", "Temporary reference replaced help in the vacated top slot");
        }
        if(flags & RESTORE_FLAG) {
            view_stack_remove_view(stack, quick.view);
            active[3] = false;
            view_stack_add_view(stack, guide.view);
            active[2] = true;
            FURI_LOG_I("StackRestore", "Help restored above the retained settings and base layers");
        }
        if(flags & REMOVE_FLAG) {
            view_stack_remove_view(stack, guide.view);
            active[2] = false;
            FURI_LOG_I("StackRestore", "Help closed; settings layer is exposed");
        }
        if(flags & EXIT_FLAG) done = true;
    }
    view_holder_set_view(holder, NULL);
    for(size_t i = 0; i < 4; ++i) if(active[i]) view_stack_remove_view(stack, children[i]);
    view_stack_free(stack);
    for(size_t i = 0; i < 4; ++i) view_free(children[i]);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return 0;
}
'''
cases.append((appid,entry,code,
'''Create a three-layer profile screen: base page, retained settings layer, and help overlay. OK on help requests that the app thread remove help and add a temporary quick-reference child; Back on the quick reference requests removal and re-adds the same help child. Back on restored help closes it. Perform every add/remove in the app thread after child callbacks return. The implementation must track which children are currently installed and account for first-empty-slot placement so the restored help stays above settings. Detach the stack root before removing/freeing children; no child may also be attached to ViewHolder.''',
'''This is a temporary layer substitution with restoration of an existing child, rather than a new-screen navigation demo. It tests removal/re-add ownership, the first-empty-slot rule, and preserving lower layers while callback-triggered transitions are deferred.'''))
# ASCII modal prompt with selective character routing
appid='b035_train_stack_04'; entry=appid+'_app'
code=common+cleanup+r'''
int32_t b035_train_stack_04_app(void* context) {
    UNUSED(context);
    AppSignals signals = {.app_thread = furi_thread_get_current_id()};
    Layer digits, prompt;
    layer_init(&digits, &signals, LayerAsciiDigits, 0, "SERIAL FILTER", "Digits reach the search field");
    layer_init(&prompt, &signals, LayerAsciiPrompt, 0, "CLEAR FILTER?", "Type Y or N; other chars pass");

    Gui* gui = furi_record_open(RECORD_GUI);
    ViewHolder* holder = view_holder_alloc();
    view_holder_set_back_callback(holder, holder_back, &signals);
    ViewStack* stack = view_stack_alloc();
    View* children[] = {digits.view, prompt.view};
    bool active[] = {true, true};
    view_stack_add_view(stack, digits.view);
    view_stack_add_view(stack, prompt.view);
    attach_stack(holder, gui, stack);

    bool done = false;
    bool prompt_active = true;
    while(!done) {
        uint32_t flags = wait_for_event(EXIT_FLAG | ANSWER_YES_FLAG | ANSWER_NO_FLAG | DIGIT_FLAG);
        if(flags & (ANSWER_YES_FLAG | ANSWER_NO_FLAG)) {
            const bool clear = (flags & ANSWER_YES_FLAG) != 0U;
            if(prompt_active) {
                view_stack_remove_view(stack, prompt.view);
                active[1] = false;
                prompt_active = false;
            }
            FURI_LOG_I("StackAscii", "Prompt answer: %s", clear ? "clear" : "keep");
        }
        if(flags & DIGIT_FLAG) {
            FURI_LOG_I("StackAscii", "Digit passed to the underlying serial filter");
        }
        if(flags & EXIT_FLAG) done = true;
    }
    view_holder_set_view(holder, NULL);
    for(size_t i = 0; i < 2; ++i) if(active[i]) view_stack_remove_view(stack, children[i]);
    view_stack_free(stack);
    view_free(digits.view);
    view_free(prompt.view);
    view_holder_free(holder);
    furi_record_close(RECORD_GUI);
    return 0;
}
'''
cases.append((appid,entry,code,
'''Implement a serial-number filter with a top ASCII confirmation prompt. The prompt consumes Y/y and N/n and posts the corresponding decision to the app thread; all other characters return false so the lower filter receives digits. After a decision, the app thread removes the prompt, leaving the filter mounted. Back exits through the ViewHolder callback. Use ViewStack ASCII routing, maintain the installed-child set, and detach the stack before removing/freeing children.''',
'''This targets ViewStack ASCII propagation and selective character consumption, which differs from key-event modal routing. The prompt accepts only its decision alphabet and lets unrelated printable input reach the underlying filter.'''))

rows=[]
for appid,entry,code,prompt,rationale in cases:
 paths=base_paths + (number_paths if appid.endswith('_02') else [])
 cand_id=appid
 seed={
  'candidate_id':cand_id,
  'bucket':'B',
  'developer_prompt':prompt,
  'architectural_explanation':rationale,
  'task_category':'native_app_synthesis',
  'task_family':'gui_view_stack_input_composition',
  'source_paths':paths,
  'sha256_hashes':{p:manifest[p]['sha256'] for p in paths},
  'git_blob_shas':{p:manifest[p]['git_blob_sha'] for p in paths},
  'source_repo':'Momentum-Firmware','repo_key':'momentum','git_commit':'d3f89dfe2ef6b01839201598e9be1590cba80322',
  'license':'GPL-3.0','pin_version':1,'origin_type':'pinned_corpus'
 }
 seed['exact_answer_files']={'application.fam':fam(appid,entry),'main.c':code}
 seed['initial_broken_files']={}
 rows.append({'id':appid,'split':'train','scenario':prompt.split('.')[0],
              'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-d5ec-71e3-b62a-5a5886052e9c'},
              'seed':seed})
(out/'train_candidates.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
print('rows',len(rows),'sha256',hashlib.sha256((out/'train_candidates.jsonl').read_bytes()).hexdigest())
