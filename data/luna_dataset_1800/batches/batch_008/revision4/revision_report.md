# Batch 008 immutable Back callback setup revision 4

Corrected the callback setup order in the 20 accepted TRAIN rows selected by `train_expansion_round3_review.json`. For each row, the new code was copied from the current `revision3/run/release/train.jsonl` answer, then only the three setup calls were reordered: set Back callback, attach the holder to GUI, set the active view. No prompt, control flow, cleanup, API, or source binding changed.

The rejected `b008_train_byteinput_03` row is present in the candidate file unchanged and remains rejected. All 21 IDs are retained. Original generation lineage is separated in `generation_lineage.json`; `generator.session_id` for the 20 edited rows records the current editor session. No SDK build was run; independent review/build is required.

Candidate SHA-256: `1cbc1542d1b9abbab911730963c18d30142c97ab9d50e62bbe44b6f4d9b46553`.
