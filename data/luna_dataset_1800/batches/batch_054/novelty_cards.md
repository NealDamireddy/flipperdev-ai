# Batch 054 novelty card

The current selected TRAIN export is consulted at authoring time; the candidate extends accepted `b024_train_array_02` (`scale_simple_array`, `lib/toolbox/simple_array.c/.h`) and preserves its owned-label deep-copy snapshot.

- **`b054_train_extend_array_membership_transaction`** — Adds an ordered transactional membership editor over a fixed three-slot SimpleArray. The nearest existing candidate is `b034_train_extend_array_batch_atomic`, which batch-updates values for a fixed set of named records and rejects duplicate/unknown keys. This candidate changes membership: it validates inserts/deletes against a staged bounded set, stably compacts deletes, permits a later insert to reuse the freed slot, and commits owned labels only after all operations validate. The table's capacity, order, values, and label ownership are checked on late failure; an independent pre-edit SimpleArray copy remains unchanged. No SimpleArray append/remove/resize API is assumed.
