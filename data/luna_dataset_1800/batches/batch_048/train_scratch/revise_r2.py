import hashlib,json,pathlib
base=pathlib.Path('data/luna_dataset_1800/batches/batch_048')
row=json.loads((base/'train_candidates.jsonl').read_text())
c=row['seed']['exact_answer_files']['main.c']
c=c.replace('#include <stdint.h>\n\ntypedef struct {', '''#include <stdint.h>

typedef enum {
    UiMessageInput,
    UiMessageAscii,
} UiMessageKind;

typedef struct {
    UiMessageKind kind;
    union {
        InputEvent input;
        AsciiEvent ascii;
    } event;
} UiMessage;

typedef struct {''',1)
c=c.replace('    FuriMessageQueue* queue;\n    FuriMutex* mutex;\n    ScrollModel model;', '    FuriMessageQueue* queue;\n    FuriMutex* mutex;\n    ScrollModel model;',1)
c=c.replace('''static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    (void)furi_message_queue_put(app->queue, event, 0U);
}
''','''static void input_callback(InputEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = UiMessageInput};
    message.event.input = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
}

static bool ascii_callback(AsciiEvent* event, void* context) {
    AppState* app = context;
    UiMessage message = {.kind = UiMessageAscii};
    message.event.ascii = *event;
    (void)furi_message_queue_put(app->queue, &message, 0U);
    return true;
}
''',1)
c=c.replace('app.queue = furi_message_queue_alloc(32U, sizeof(InputEvent));','app.queue = furi_message_queue_alloc(32U, sizeof(UiMessage));',1)
c=c.replace('''    view_port_input_callback_set(viewport, input_callback, &app);
    Gui* gui''','''    view_port_input_callback_set(viewport, input_callback, &app);
    view_port_ascii_callback_set(viewport, ascii_callback, &app);
    Gui* gui''',1)
c=c.replace('''        InputEvent event;
        if(furi_message_queue_get(app.queue, &event, FuriWaitForever) != FuriStatusOk) {''','''        UiMessage message;
        if(furi_message_queue_get(app.queue, &message, FuriWaitForever) != FuriStatusOk) {''',1)
c=c.replace('''        if(event.key == InputKeyBack && event.type == InputTypeLong) {
            running = false;
        } else {
            apply_event(&app.model, &event);
        }''','''        if(message.kind == UiMessageInput && message.event.input.key == InputKeyBack && message.event.input.type == InputTypeLong) {
            running = false;
        } else if(message.kind == UiMessageInput) {
            apply_event(&app.model, &message.event.input);
        }''',1)
if 'UiMessageAscii' not in c or 'view_port_ascii_callback_set' not in c or 'sizeof(UiMessage)' not in c:
    raise RuntimeError('ASCII preservation changes incomplete')
row['seed']['exact_answer_files']['main.c']=c
row['seed']['developer_prompt']=row['seed']['developer_prompt'].replace(
    'nonblocking copied input events, and complete detach-before-free cleanup.',
    'nonblocking copied input events and the parent ASCII callback/message path, which must consume copied ASCII events without changing the scroll model; and complete detach-before-free cleanup.'
)
row['transformation_description'] += ' Preserve the registered ViewPort ASCII callback and copied UiMessage handling as an inert event path, leaving scroll state unchanged for ASCII input.'
out=base/'train_candidates_revision2.jsonl'
out.write_text(json.dumps(row,sort_keys=True,ensure_ascii=False)+'\n')
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
