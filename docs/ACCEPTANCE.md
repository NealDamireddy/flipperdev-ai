# Version 0.1.0 acceptance

The standalone Python hardware evaluation harness passed lead acceptance on November 4, 2026. Three GPT-6.1 Sol builders handled the device backend, scenario/build interface, and independent review. The host performed the physical-device operations and managed Git checkpoints.

- **Offline:** 90 tests passed, including independently authored regression cases.
- **Live:** Official firmware 1.5.1, API 88.2, protobuf 0.25. The final counter scenario completed 42 steps and passed all 14 assertions with no cleanup errors.
- **Observed behavior:** zero on launch; increments through eight; unrelated key leaves count unchanged; ninth OK stays at eight; Back exits; relaunch resets to zero; final loader idle.
- **Independent evidence:** all 47 final-run artifacts and 12 screenshots checked, including 98,304 pixel comparisons against raw framebuffers. The transferred FAP and remote pre-launch downloads match the archived build. The separate log test confirms activation, Ctrl+C cancellation and clean release; it contains no app log events.
- **State left on device:** test app installed at `/ext/apps/Tools/hw_verify_counter.fap`, app exited. Device firmware was not changed.

The [independent review](../evidence/independent_review.md) is retained. The machine-readable acceptance and offline test output under `evidence/acceptance/`, and the final live report/captures under `evidence/live_counter_final/`, were removed during cleanup. The claims above describe historical acceptance; the omitted raw artifacts cannot be independently checked from this Git checkout. The small exact installed FAP is archived with the build receipt for provenance. Recompilation may change debug-link bytes; bit-identical builds are not promised.

The independent review records an initial prompt mismatch and failed storage upload; their raw failed-run directories were removed during cleanup. The upload initially encountered a missing destination and required a physical USB reconnect afterward; the backend now creates scoped parents, bounds transfer responses, and reports failures explicitly. This is not proof that every firmware disconnect can recover autonomously.

The implemented write path targets the observed firmware revision. CLI logs and RPC controls occupy separate phases. The acceptance does not establish correctness for unrelated apps, radios, GPIO peripherals, or all firmware versions. App cleanup uses the verified FAP's title and loader status; identical titles remain a limitation.

Git milestones: `9b57a63` baseline and firmware evidence; `21cafd8` Python implementation; `733c555` review fixes and code used in final live acceptance; the subsequent evidence commit is tagged `v0.1.0`. No remote repository was configured or pushed.
