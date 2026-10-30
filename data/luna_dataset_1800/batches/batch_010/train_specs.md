# Batch 010 GUI workflow drafts (not candidates)

These are 20 workflow proposals for a later train-only batch, subject to reviewer findings on the current GUI pilot. They describe behavior/control flow rather than label or ID variations. All use only the approved GUI train families and incidental `Gui`/`ViewHolder` host plumbing. Code must bind to the pinned headers and registry sources before authoring. No proposal asserts actual visual layout, physical input, callback ordering, or device behavior based on source/compile alone.

## Submenu selection

1. **Import action state machine.** Use stable unique action IDs for “scan”, “import”, and “cancel”. A callback stores the selected action in app-owned state; after detaching the current view, the app routes to the corresponding phase and rebuilds the next submenu. Verify the chosen ID mapping and context lifetime; do not invoke the callback manually as if an event occurred.
2. **Short confirm versus long help.** Use the extended callback's `InputType` to make a short select confirm the selected export format and a long select set a help-request state. Keep the item ID and input class as independent callback fields, then branch in app flow. Source-review callback type and enum contract first.
3. **Dependent submenu rebuild.** Selecting a profile records the profile and then detaches/rebuilds a second submenu from available operations. Ensure callback context and IDs remain valid across both views and no stale row from phase one survives.

## VariableItemList settings

4. **Commit a staged configuration.** Change callbacks update a draft structure; a separate apply/cancel flow commits or discards it. Keep contexts distinct per item and map each index to an explicit option value/text so display labels are not treated as persisted values.
5. **Mode-dependent option count.** A mode item changes the valid count of a dependent item. Before reducing values, clamp the dependent item's current index to the new range, set corresponding text, and only then expose the updated list. Verify ordering against source behavior.
6. **Lock state follows prerequisite.** A prerequisite setting controls whether an advanced item is locked. Callback state records prerequisite transitions; update the advanced lock and explanation, preserving item context and only offering valid draft values while unlocked.

## TextInput

7. **Validated device identifier.** Configure a caller-owned bounded buffer and custom validator that checks a specified identifier grammar and fills an error string on rejection. The result callback signals accepted text to app-owned state; preserve validator/context/error/buffer lifetime through detach. Do not claim keyboard-driven validation was exercised.
8. **Safe storage basename entry.** Enable the illegal-symbol keyboard and validate a bounded basename against separators, reserved punctuation, and control bytes. The result callback signals the app; only after detachment should the app accept the caller-owned name buffer.
9. **Parse and confirm a typed endpoint.** Validate a bounded endpoint string, split it into explicit fields using checked offsets, and route accepted fields to a confirmation state. Treat malformed offsets/lengths as rejection, keep parse state separate from TextInput callback context, and avoid claims about entered values.

## ByteInput

10. **Validate before saving a packet.** Changed callback marks draft bytes dirty; save callback copies the caller-owned bytes to a stable app record and validates a pinned-format checksum before transitioning to saved/error state. Confirm callback signatures and ownership; do not assert the editor caused a change.
11. **Edit fields with derived preview state.** Use a fixed caller-owned byte array; the change callback updates a separate derived summary from bytes, and save callback records the committed version. Keep the preview model alive until detach and ensure every read respects the declared byte count.
12. **Rollback on cancel.** Keep original and draft arrays with equal validated capacity. Bind only draft to ByteInput; save copies draft to committed state, while cancel restores draft from original after detaching. Do not read a callback-mutated buffer after its lifetime.

## ButtonMenu

13. **Apply/discard transaction.** Assign stable unique action IDs to Apply and Discard, record callback ID and `InputType`, and branch to commit or restore in app logic. Do not confuse ID with row position; keep context and borrowed label storage alive.
14. **Paired hold confirmation.** Use a Common item whose pinned callback contract reports Press and Release. Retain the press state without waking the app; only a matching release signals the app thread and arms the maintenance action. Ignore unrelated callback event types and preserve context through detachment.
15. **Multi-phase action menu.** A selected action produces a result model; after detaching, reset and repopulate the menu for a follow-up choice using disjoint IDs. Ensure reset removes stale options and selected state is meaningful in the rebuilt set.

## Widget composition

16. **Retry/continue operation state.** Build a status panel with a button whose callback records an enum action in persistent app state. The app thread consumes that state and rebuilds the widget for retry or continue after detaching; use the exact `ButtonCallback` signature.
17. **Acknowledge then update model.** Button callback changes an acknowledgment field only; app control flow observes it and updates an operation record before rebuilding the status content. Do not claim a button was pressed or that the text rendered as expected.
18. **Bounded threshold stepper.** Widget callbacks select decrement, increment, or apply. After each signal, detach/free the old widget, update the bounded draft on the app thread, format a new summary string, and rebuild until Apply or Back.

## Popup feedback lifecycle

19. **Cause-agnostic completion stage.** Popup callback sets only a generic “popup closed” state. The app advances to the same next stage regardless of whether the callback came from a short key or timeout, because the callback has no cause argument.
20. **Reset and reuse for sequential notices.** After one popup view is detached, reset it, bind a second static message and a new live context, then present again. Verify reset clears old callback/context/timeout settings; callback handling remains cause-agnostic.

## Authoring and verification constraints

A later batch should bind every API and source path to the frozen train registry, use actual session provenance, include complete `.fam` and `.c` files, and structurally preflight referenced static helpers, callback signatures, lifetimes, and detach-before-free order. Reviewer-owned SDK builds determine compile viability; source or compile review cannot establish visual/device behavior.
