# Batch 032 native TRAIN candidates

Eight source-grounded apps cover both newly registered TRAIN families: four PrettyFormat workflows and four Property emission workflows. They use fixed independent expected outputs and exercise separate contracts.

PrettyFormat cases cover canonical aligned uppercase byte columns with ASCII substitution; partial-row hex padding and the final-byte newline rule; appending to an existing FuriString plus zero-length input; and the 256-byte output cap with a 256/257 boundary check. The input pointer remains non-null for the zero-length case and `num_places` is always positive.

Property cases cover hierarchical key joining and direct string passthrough with both last-flag values; correctly typed mixed variadic formatting; callback copies retained across reusable scratch-buffer changes; and a one-part key with a direct C string. Callback context is live through all synchronous emissions, and every callback copies borrowed arguments before returning.

The first host trial exposed two mistaken expected strings in the partial-row layout and trailing hex space; these were corrected to match the pinned implementation. A later trial showed the final input byte omits the newline, and the prompt, rationale, and golden value were aligned with that behavior. The final exact candidate file was run against actual pinned `pretty_format.c`, `property.c`, and `furi/core/string.c`; all eight apps passed. No API behavior was mocked. No SDK build or device UI run was performed.
