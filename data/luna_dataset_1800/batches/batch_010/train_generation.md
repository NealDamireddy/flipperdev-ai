# Batch 010 train GUI workflows

Authored 20 complete train candidates across the seven GUI train families in the frozen registry. Each row contains a complete `.fam` and `.c`, pinned manifest source bindings/hashes, GPL-3.0 attribution, `pinned_corpus` provenance, and the observed Luna author session. The output keeps one family per candidate and uses only that family’s registry sources plus the previously approved incidental GUI/ViewHolder/thread/record host plumbing.

| Family | Count | Workflow behavior |
|---|---:|---|
| `gui_submenu_selection` | 3 | Two-stage import/source route; extended callback dispatches short versus long action only; profile choice builds dependent operation menu |
| `gui_variable_item_settings` | 3 | Staged radio configuration with explicit Apply/Discard rows; mode-dependent range reduction with index clamp; prerequisite-driven lock transition |
| `gui_text_input_validation` | 3 | Validated device code parsed after completion; storage-safe basename validator with illegal-symbol keyboard enabled; bounded host/port validation and parsing |
| `gui_byte_input_buffer_editing` | 3 | Versioned record validation at save; callback-maintained derived checksum state with independent post-detach verification; save-versus-back rollback transaction |
| `gui_button_menu_actions` | 3 | Apply/discard configuration; target selection then dependent action menu; Common-item press/release pair gates destructive intent |
| `gui_widget_composition` | 3 | Retry/continue updates operation state; bounded threshold stepper rebuilds after each callback; acknowledgment advances job summary |
| `gui_popup_feedback_lifecycle` | 2 | Cause-agnostic timed completion advances app state; sequential notices detach/reset/reuse the popup |

## Event and lifetime handling

Callbacks that drive a state transition write caller-owned context and set an event flag for the app thread. The app thread waits for either its callback event or host Back, rejects `FuriFlagError`, detaches the ViewHolder before freeing or resetting a module, then processes the callback state and builds the next phase. Exceptions are deliberate: variable-item value-change callbacks update the draft but wait for explicit Apply/Discard Enter rows; the ButtonMenu Common hold-confirm callback records Press and signals only on matching Release; Popup callbacks signal a generic closed event because pinned Popup source consumes short keys and also invokes the callback on timer expiry without identifying the cause.

The source/API checks used the pinned Momentum headers and implementations. In particular, TextInput buffer sizes are byte capacities with maximum string length `size - 1`; VariableItemList enter callback index is a row position; ButtonMenu Common items report Press/Release while Control items report Short; Widget button callback is `(GuiButtonType, InputType, void*)`; Popup callback is cause-agnostic. Popup samples therefore use callback signaling rather than depending on ViewHolder Back for a short Back key that Popup consumes.

## Preflight and limitations

The author-side preflight passed for 20 unique candidate IDs: split/family assignment, exact `.fam`/`.c` file set, per-source manifest hashes, GPL attribution, source-path scope, syntactically formed include directives, static-function reference checks, lightweight C delimiter/string balance, and callback-event/error-flag/detach ordering checks. Targeted checks confirmed the extended submenu ignores non-Short/Long events, variable-item Apply/Discard are distinct rows by callback position, the basename form enables illegal-symbol keys, ButtonMenu hold-confirm handles Press/Release, and Popup waits for its callback event.

No SDK build, emulator/device run, UI rendering, or physical-input test was performed. These are author candidates for independent SDK and semantic review, not accepted dataset rows. Source inspection can verify callback/API contracts but cannot show that a user generated those events or that the UI rendered as intended.

## Revision 2 semantic corrections

`train_candidates_revision2.jsonl` preserves all 20 candidate IDs and row order. Only the C answer changed for four reviewer-rejected rows; the other 16 rows, including rejected `b010_train_popup_01`, are byte-for-byte unchanged as serialized JSON values.

- `b010_train_varitem_02`: after the mode event and view detachment, update the Mode item text to match the selected Wide/Narrow index, alongside the existing channel index clamp, range, and label update.
- `b010_train_varitem_03`: after detachment, update the prerequisite value label to On/Off before relocking or unlocking the dependent setting.
- `b010_train_textinput_03`: validate and parse `host:port` into app-owned host and port fields after detaching the entry view. Then enter a separate confirmation TextInput state that accepts only `YES`; the endpoint reaches `EndpointConfirmed` only after that callback. Both input buffers and callback contexts remain alive until their view detaches.
- `b010_train_widget_01`: after detaching/freeing the Widget, dispatch Left to increment retry state and rebuild the retry-status view; dispatch Right to the Continue completion state. The callback records a short button event and signals the app thread; Back exits without either action.

The revision writer preflight checked preserved IDs/order and row metadata, exactly these four C-answer changes, complete `.fam`/`.c` pairs, include syntax, static-function reference counts, and targeted state-transition markers. No SDK build or device/UI interaction was run; the reviewer owns fresh build and semantic review.
