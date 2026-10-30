# Batch 008 GUI training pilot

Created 21 train candidates: three in each of the seven GUI source groups approved in `gui_expansion_review_v1.json`. Each program uses ViewHolder only as single-view host plumbing. It waits for the host back callback, detaches the view before freeing the module, and closes the GUI record. No ViewDispatcher or DialogEx behavior is used.

| Family | Candidates | Behavior clusters |
|---|---|---|
| `gui_submenu_selection` | 3 | Unique callback IDs through label update/removal; locked row with separate enabled action; extended callback signature/context |
| `gui_variable_item_settings` | 3 | Explicit index clamp after range shrink; independent per-item contexts; lock/unlock while retaining the explanation |
| `gui_text_input_validation` | 3 | Caller-owned result buffer capacity/lifetime; custom validator and error string; detach/reset/rebind before the next buffer/context |
| `gui_byte_input_buffer_editing` | 3 | Persistent packet buffer with distinct callbacks; capacity check before binding; separate dirty/save callback wiring |
| `gui_button_menu_actions` | 3 | Stable callback IDs versus row positions; common/control button configuration; reset and repopulate across workflow phases |
| `gui_widget_composition` | 3 | Text plus action button; reset/rebuild owned elements; bounded text box and scroll region configuration |
| `gui_popup_feedback_lifecycle` | 3 | Timed popup setup; timeout-disabled notice; detach/reset/reconfigure lifecycle |

## Provenance, constraints, and review status

Each row uses its approved family’s pinned module `.h` and `.c` sources, plus common GUI host plumbing (`ViewHolder`, GUI record, and thread flags). All source SHA-256 and Git blob hashes match the corpus manifest at Momentum commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Rows are assigned to train, carry `GPL-3.0` attribution, and record native Luna authoring (`gpt-6-luna`, medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`). No firmware files were modified.

I followed the reviewer’s source constraints: submenu/button-menu callback IDs are unique; range reduction clamps the current variable-item index; text/byte result buffers and callback contexts remain alive while attached; borrowed ButtonMenu and Popup text is static; widget-owned elements are freed only after detaching; and Popup examples never infer whether `PopupCallback` came from a key or timeout. TextInput validator tests invoke the custom validator directly and check the configured callback/context, not a keyboard event.

Schema, registry split, provenance, include syntax, source hash, unique ID, and view detach/free preflight passed for all 21 rows. No SDK build or runtime interaction test was run. Compilation/source review cannot establish actual callback ordering, entered values, visual correctness, or device behavior; reviewers should check API signatures and resource lifetimes independently.

## Revision 2 author correction

`train_candidates_revision2.jsonl` preserves all 21 candidate IDs, order, prompts, scenarios, family assignments, provenance, and `.fam` files. Only C answers changed. The correction removes seven unused static callback helpers identified by the reviewer, rejects `FuriFlagError` before checking the back flag (all 21 shared host functions), changes `widget_action` to the pinned `ButtonCallback(GuiButtonType, InputType, void*)` signature, and renames TextInput's local validator state to avoid shadowing the app entry parameter. The writer helper now strips unreferenced static callback definitions and checks for remaining unused static definitions. Its generated 21-row scratch output passed the same structural checks. No SDK build was run; the reviewer owns compilation and final acceptance.

## Revision 2 follow-up semantic corrections

After an additional independent source/semantic review, revision 2 also gives the first variable-item callback a live `SettingContext` (the callback dereferences its context), makes the extended submenu callback store both the selected ID and `InputType` into its live context, uses the pinned widget button callback signature `(GuiButtonType, InputType, void*)`, and avoids shadowing the TextInput app entry parameter. The writer helper emits these fixes and its structural preflight again passed all 21 rows. The original submenu pilot has a reviewer-reported SDK finding; revision 2 is awaiting a fresh reviewer build. No SDK compile or runtime claim is made here.

## Revision 3 Popup event wakeup

`train_candidates_revision3.jsonl` preserves revision 2 except for the three Popup C answers. Pinned Popup source invokes its callback for every short input and timer expiry and consumes short inputs when a callback is configured; therefore the previous ViewHolder-back-only wait could hang. Each Popup callback now signals the app thread through a live context containing its thread ID, and the Popup-specific host wait accepts either the callback signal or host back event while rejecting flag errors. Context remains live through detach and cleanup. This corrects wait/event wiring without attributing a callback to a key or timeout. No SDK build was run; fresh review is required.
