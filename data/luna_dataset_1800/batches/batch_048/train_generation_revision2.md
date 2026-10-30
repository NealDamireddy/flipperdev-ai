# Batch 048 revision 2

Revision 2 preserves the single candidate ID, navigation model, render snapshot, and transition oracle from revision 1. It restores the parent's copied ASCII-event path: `UiMessage` carries either a copied `InputEvent` or `AsciiEvent`, the ASCII callback queues nonblocking and returns handled, and app-thread dispatch consumes ASCII messages without changing navigation or bookmarks. Render refresh, model snapshot, and cleanup behavior remain as before.

Candidate JSONL SHA-256: `5709092d74bd582865d4652ebaf39d11b73a32296bd4dc1f7177faee17ddeae0`. `RawCandidateSeed.model_validate` and callback/source structure checks passed. Parent remains accepted `b036_train_canvas_scroll_sections`, with exact FAM/C base files. Selected export snapshot remains `export_auto_07ea298bdbcc1aa1` at 463 accepted and manifest SHA-256 `2d41213ecd246d11a620925b7c4953e0835bb4bc536cfaccf3a444b2d3b1d444`.

No GUI runtime simulation or performance measurement was run. Fresh SDK/source review remains with the independent reviewer.
