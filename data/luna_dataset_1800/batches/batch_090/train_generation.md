# Batch 090 author report

Two original TRAIN apps in registered `gui_canvas_viewport_interaction`; both rows passed RawCandidateSeed validation with repository `.venv/bin/python`. Canvas/ViewPort source bindings are pinned to Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322` under GPL-3.0 with exact file hashes in each seed.

The timeline app conserves a 60-unit total across bounded split/reorder/merge actions and one-step undo, including selection/ID allocator state. The conversion panel stages units and value separately, validates before publishing a fixed-point conversion, and retains the last good result on failure. Both apps use copied nonblocking input events and zero-timeout draw snapshots released before Canvas calls. The independent Python result oracle passed; root-requested harness execution of exact extracted candidate C model functions is also required and will be recorded separately.

No SDK build or GUI/device simulation by author. Candidate SHA-256: `4566d693a7958da58a6806638d6970039e7e4f6c1730949fb604a37b8ed250a2`.

## Exact C model-fragment execution

The root-requested isolated host harness compiled and ran the exact extracted TimelineApp and UnitPanelApp model declarations/helpers/input reducers under `-Wall -Wextra -Werror`. It checked split/reorder/merge/undo with the 60-unit invariant, capacity and minimum-duration boundaries, conversion rounding, same-unit rejection, zero-value rejection, and preservation of the last committed result. See `data/luna_dataset_1800/host_oracle_trial/gui_model_support/run9/report.json` for per-fragment hashes/ranges, candidate-answer hashes, compiler commands, and exit codes. This exercises only extracted pure model code; it is not a GUI, mutex, queue, RTOS, or device simulation.
