# Batch 037 immutable revision 2

Removed unused static waveform helper functions from each per-row `main.c` to address the reviewer’s `-Werror=unused-function` diagnostics. The required helpers remain: metadata has none; NEC encoder uses NEC fixture + drain; protocol-switch encoder uses both fixtures + drain; decoder cases include only their protocol fixture builder. App behavior, prompts, expected outputs, IDs, split, and provenance are unchanged.

No SDK build was run by the author; the independent reviewer is rerunning all seven. The isolated actual-source codec probe remains passing and does not substitute for that per-app gate.

Candidate SHA-256: `bed83363adc44fc039c0d23f58455e217c9e3d3e707f364bf2ecbf7d8519a1f5`.
