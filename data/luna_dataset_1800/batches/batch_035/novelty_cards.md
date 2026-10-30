# Batch 035 ViewStack novelty cards

Target: registered TRAIN family `gui_view_stack_input_composition`. Pinned source contract: `data/luna_dataset_1800/family_registry.json` and `data/luna_dataset_1800/train_expansion_round2_review.json` (`view_stack` group). These are application workflows that use ViewStack as the sole root attached to one ViewHolder.

| Candidate | Closest prior workflow | Distinct behavior exercised |
|---|---|---|
| `b035_train_stack_01` | `b010_train_submenu_01` (deferred menu transition) | A modal View consumes every short key so the lower editor cannot observe OK. Its Back callback posts a request, and the app thread removes the modal after callback return; a subsequent OK then reaches the lower child. This tests top-down input interception and resumption of the same mounted child. |
| `b035_train_stack_02` | `b033_train_number_01` (real NumberInput commit flow) | A help overlay shares a ViewStack with the actual NumberInput view. It consumes only Back and returns false for editor keys, then the app thread removes it while the NumberInput child remains installed and receives a save. This tests selective pass-through and module-child ownership. |
| `b035_train_stack_03` | `b010_train_submenu_03` (replace one menu with another) | A temporary quick-reference layer replaces a help layer and then restores that same help child above two retained lower layers. It tracks the active set and relies on re-adding into the vacated top slot. This tests temporary layer restoration and first-empty-slot ordering. |
| `b035_train_stack_04` | `b008_train_textinput_01` (character input) | An ASCII confirmation layer consumes only Y/N while other characters reach the mounted serial filter underneath. After a decision, the app thread removes the prompt. This targets ViewStack's separate top-down ASCII dispatch path and selective character routing. |

All child callbacks only signal the owner thread. Stack add/remove operations happen in the app thread. The stack root is detached from ViewHolder before children are removed or freed; the NumberInput module is freed only after it has been removed from the stack.
