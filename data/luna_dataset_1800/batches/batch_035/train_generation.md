# Batch 035 generation report

Authored four complete TRAIN examples for registered family `gui_view_stack_input_composition`; stopped at four because they cover four separate behaviors without needing quota padding: modal key interception, selective key pass-through to a real NumberInput child, temporary child replacement/restoration, and selective ASCII routing.

## Source and contract review

Read the pinned `Momentum-Firmware` implementation and headers at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`. Source manifest records all files as GPL-3.0. The ViewStack implementation stores at most three children, draws slot order bottom-up, dispatches input and ASCII from highest slot to lowest until a callback consumes the event, and fills the first empty slot on add. The source implementation asserts when removing a child not present, so each candidate tracks active children and removes only installed views. The root View is the only View attached to the ViewHolder.

The child callbacks signal the app thread and return. The app thread performs all ViewStack mutations after the callback returns. Cleanup detaches the root before removing children, frees the stack after removal, then frees each independently owned child. Candidate 02 adds the real NumberInput module as a child, installs its callback and valid bounds before attachment, and frees it only after stack removal.

Pinned source files and provenance are recorded in each RawCandidateSeed's `source_paths`, `sha256_hashes`, and `git_blob_shas`. Base support files are View, ViewHolder, GUI, Canvas, Record, and Thread APIs. Candidate 02 additionally binds NumberInput sources.

## Candidate rows

- `b035_train_stack_01`: modal key interception and lower-view resumption.
- `b035_train_stack_02`: pass-through help over NumberInput, save callback, and child lifetime.
- `b035_train_stack_03`: temporary layer substitution and restoration above retained layers.
- `b035_train_stack_04`: selective ASCII interception with fallback to the underlying filter.

All rows use the observed native Luna generator metadata: `gpt-6-luna`, medium effort, `native_agent_authored`, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`.

## Scope and checks

- No firmware or SDK files were changed.
- No SDK build or GUI runtime claim was made; independent review/build remains pending.
- Candidate JSONL rows passed `RawCandidateSeed.model_validate` for all four rows using the repository `.venv/bin/python`; pinned source SHA-256 and Git blob checks also passed.
