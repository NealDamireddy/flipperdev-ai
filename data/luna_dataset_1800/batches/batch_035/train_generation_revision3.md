# Batch 035 immutable revision 3

Addressed the independent reviewer’s model race finding for `b035_train_stack_04`: the mutable query model now uses `ViewModelTypeLocking`. Input and ASCII callback model access paths commit/unlock before returning, including unhandled characters and full-capacity digit input. The app-thread Y reset also commits/unlocks after clearing. Draw accesses happen through the normal view draw path, which holds the model lock. Other three candidate rows are byte-for-byte equivalent as JSON objects to revision 2.

Candidate SHA-256: `85f9512c3ce4b8a7ab5540ebebbe4d04e95c6cdecb7304046e8a29ad2e4e2faf`. No author SDK build; reviewer fresh gate requested.
