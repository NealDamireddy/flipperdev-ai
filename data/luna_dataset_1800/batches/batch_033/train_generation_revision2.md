# Batch 033 immutable revision 2

This revision corrects the ViewHolder setup order in all four NumberInput examples. Each app now installs the Back callback before attaching the holder to the GUI and before exposing the NumberInput view. This closes the brief interval in which Back could arrive before the callback was installed.

Candidate IDs, prompts, provenance, licensing, bounds, task behavior, application metadata, and all other answer content are preserved. Only the three adjacent ViewHolder setup statements in each `main.c` were reordered.

Validation: all four rows passed `RawCandidateSeed.model_validate` using the repository `.venv/bin/python`; callback ordering and all unchanged fields were checked against revision 1. No SDK build or GUI runtime was performed.
