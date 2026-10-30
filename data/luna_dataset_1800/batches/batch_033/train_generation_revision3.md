# Batch 033 immutable revision 3

This revision corrects the history-resize task to follow the pinned allocator contract. The app uses `malloc` for initial and replacement buffers without recoverable null-return branches. The replacement is still allocated before any history metadata changes, records are copied in chronological order, and the pointer/capacity/head/count are swapped only afterward. The prompt and explanation now state that out-of-memory is fail-fast in the pinned Furi heap.

All four candidate IDs are preserved. Rows 01, 02, and 04 are byte-identical to revision 2. Row 03 retains the same application behavior apart from removing unreachable allocation-failure branches and updating the prompt/rationale. All `RawCandidateSeed` source paths and hash records are preserved unchanged.

Allocator contract evidence read from the pinned tree: `furi/core/memmgr.c` (GPL-3.0, SHA256 `4890088e2130fd6a002837ced18f686602246a99cd3f1164eac9f749843b6a7d`, blob `a3bbf4556aecd8aa50a9723ef48acd7387590d7f`) forwards `malloc` to `pvPortMalloc`; `furi/core/memmgr_heap.c` (MIT, SHA256 `27c2e96f5aca91abf28a111b74c522812f6210fb89ed6fca19ef94a87fdce0d8`, blob `3ce0558a3b194f44a62c7acb414936b5289b60cb`) applies `furi_check` to the nonzero allocation result. These mixed-license allocator files are cited here as reviewed contract evidence, not added to the candidate's single-license source binding.

Validation: all four rows passed `RawCandidateSeed.model_validate` using `.venv/bin/python`; source-path/hash/blob records matched revision 2. No SDK build or GUI runtime was performed.
