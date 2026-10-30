# Batch 040 revision 4

This immutable pass is based on revision 3 and changes only the token-redactor C formatting to resolve two fresh SDK `-Wmisleading-indentation` findings. Both `if` bodies are now braced and their following statements are placed on separate lines. Empty input, trailing empty fields, oversized input, malformed-field handling, output preservation, all IDs, other rows, prompts, and source lineage are unchanged.

The actual pinned-source parent/extension host pair passed in `data/luna_dataset_1800/host_oracle_trial/batch040_r4_token_pair/report.json` (SHA-256 `7c5945be8909d2cc7059bf7a7eafcafd23a9ae97fbf12eed3accdccb44741799`). The run used the exact accepted `b001_train_str_05` parent and B040 r4 answer. No SDK build was run by the author; the reviewer owns the fresh SDK build.
