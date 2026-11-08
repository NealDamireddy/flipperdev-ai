# First tuned-model / hardware-agent integration test

On November 7, 2026 (America/New_York), the fine-tuned Qwen checkpoint generated
an Official 1.5.1 counter application through the new integrated harness. The
first live workflow completed its frozen hardware contract successfully.

- Qwen used four turns, 53,877 prompt tokens and 2,887 completion tokens. It first
  used an undeclared `osDelay`, then introduced incorrect `furi_record_close`
  arguments while repairing. Compiler feedback and hash-guarded edits led to a
  successful build. No host-authored source correction was applied.
- Exact generated FAP SHA256:
  `5157fa88248d061e6016f596c56ab2c3fcb7a256439f0c344f2e997c89129681`.
- The `gpt-6.1-sol` verification supervisor used separate contract-author,
  contract-review and evidence-review calls through the existing Codex login.
- Physical execution completed 42 steps: **16 assertions passed**, and all
  **8 mandatory interactive acceptance checks passed**. This covers sampled
  counter states zero through eight, ninth-press saturation, unchanged Up,
  exit and relaunch/reset. It does not prove arbitrary timing or event behavior.
- Cleanup removed the generated temporary application. Final device health
  reported the same device idle, with serial ownership released and no cleanup
  errors.
- The cloud job reached **JOB_STATE_CANCELLED** after the development stage.
  Estimated compute was **$2.76**, within the approved $10 session cap. This is
  elapsed-time catalog pricing, not a reconciled invoice. Persistent storage is
  outside that estimate.

## The test also exposed a model-quality limitation

The generated input callback uses `furi_mutex_acquire(..., FuriWaitForever)`.
That does not satisfy the requested nonblocking-callback design. The independent
contract reviewer explicitly identified it and distinguished contract adequacy
from proof of every source requirement. The source remains unchanged so this
result faithfully records what the fine-tuned model produced.

The harness therefore records PASS for the frozen hardware plan and required
policy, while `full_request_verification` is **NOT_ESTABLISHED**. Host behavior
checks were not run. The evidence reviewer assessed structured observations and
artifact metadata; it did not independently inspect images or files.

The next engineering improvement is to turn source-level requirements such as
nonblocking input into enforced checks and feed failures back into a new bounded
repair attempt. This first bridge reports hardware feedback; it does not yet
perform automatic source repair after hardware review.

## Validation and retained evidence

- Root offline suite: **304 passed, 75 deselected**.
- Focused bridge suite with the real Official compiler and supervisor creation:
  **7 passed**. After adding full zero/one cell assertions, baseline validation
  and all **6 offline bridge checks** passed again.
- Reopening the completed live result through `verify` returned its recorded
  outcome without reinstalling or rerunning hardware. The summary now explicitly
  distinguishes the hardware acceptance scope from full request verification.
- Final combined-workspace check: **311 development offline tests passed**
  (75 deselected) and **528 hardware tests passed**. Concurrent Studio/inference
  changes were preserved. The firmware-target/download test was updated to mock
  the newly added readiness probe, keeping that test offline; readiness itself
  has separate tests.
- `git diff --check`: passed.

Selected receipts, source and the count-eight screenshot accompany this report.
`summary.json` records their hashes and the complete local run directory. Raw
serial captures, screenshots, model transcripts, immutable snapshots and durable
job state remain in that local directory. Copied receipts retain original raw
artifact paths; this selected evidence directory is not a standalone replay
bundle. The exact downloadable FAP remains in the local run's `handoff/app.fap`.

See [the harness guide](../../docs/INTEGRATED_HARNESS.md) for repeatable commands
and recovery limits.
