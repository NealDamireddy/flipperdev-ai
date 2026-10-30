# Batch 032 revision 2

This revision preserves all eight candidate IDs and rows except `b032_train_pretty_truncation_cap`. The 256-byte fixture now has a unique byte at input index 255, counts 16 rendered rows, and verifies exactly 255 zero-byte tokens plus that unique final byte. The 257-byte case counts 256 emitted tokens, checks the truncation notice, and confirms the distinct index-256 marker is absent.

All eight exact apps passed a fresh actual pinned-source host run.
