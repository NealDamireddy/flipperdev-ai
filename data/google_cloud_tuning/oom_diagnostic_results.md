# Qwen 3.8 27B tuning OOM diagnosis — 2026-10-30

Original `flipper_zero` job `5429438583175905280` failed with `RuntimeError: Triton Error [CUDA]: out of memory` in a training-step backward pass on rank 7. Google Console displayed a generic internal error. It used 381 train / 98 validation examples, 3 epochs, learning rate 0.0008, LoRA adapter size 4.

| Job | Training data | Epochs | Result |
|---|---:|---:|---|
| `524877851481079808` | 100 examples with <=4,000 content characters | 1 | Succeeded |
| `7156991252737556480` | All 21 examples with >8,000 content characters | 1 | Succeeded |
| `6435289412451434496` | Original 381 examples | 1 | Succeeded; model `3003016944107388928` |

All three comparisons used Qwen 3.8 27B, learning rate 0.0008, adapter size 4. The first two used the same 20 short validation examples. The full control used the original 98 validation examples. All outputs were written to unique GCS prefixes. Training and validation dataset formats passed processing.

**Conclusion:** The long examples are not sufficient to reproduce OOM, and the full original dataset can complete one epoch on this managed setup. The original failure may have been a transient worker memory condition or a run-specific batch/packing pattern. These tests do not establish the exact cause, nor do they prove a three-epoch retry will complete. Do not remove valid long examples solely on this evidence. Evaluate the successful full-data model before deciding whether additional epochs are needed.
