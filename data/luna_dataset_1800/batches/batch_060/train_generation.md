# Batch 060 authoring report

Five TRAIN synthesis candidates were authored for the registered `train_hal_external_gpio_polling` family. Candidate JSONL SHA-256: `67bd54f8e62455e6b513ac31523d1c4d220b47d9d58b94c7842bc68a70e57f34`.

## Coverage and source contract

The five workflows cover distinct input handling: active-low two-read consensus with prior-state retention, mixed-polarity bitmask normalization, saturating rising/falling transition summaries, stateless two-bit mode decoding, and transactional selection from a six-pin profile whitelist. Every prompt states the app-level exclusive-use precondition; the GPIO HAL does not enforce ownership. Code uses only PA6, PB2, PB3, PC0, PC1, PC3, input modes, and `furi_hal_gpio_init`/`furi_hal_gpio_read`. Configured pins are restored to Analog/PullNo/Low. No output, IRQ/event, debug, speaker, IR, USB, internal, or shared peripheral pin behavior is included.

`RawCandidateSeed.model_validate`, unique IDs, family/split assignment, source hashes, FAM/entrypoint matching, allowed pin/API checks, and restoration checks passed 5/5. Source binding is `targets/f7/furi_hal/furi_hal_gpio.h/.c` and `targets/f7/furi_hal/furi_hal_resources.h/.c` at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Synthetic Boolean checks validate only app-level reducer logic; they do not model hardware state, noise, electrical levels, or real sample timing.

The latest selected export at authoring time was `export_auto_9e55a7062276f38f` (493 accepted; manifest SHA-256 `1b0e65d03f00ca284822649a9c7277b121ef37da0a39b0742a02c89574648976`). Family registry SHA-256: `456188f0017498e2ba0afa578d9df9e21cc3783aface29da7eaaf3ab4b15c24d`.

Native author metadata is `gpt-6-luna`, medium effort, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.

## Verification limits

No host GPIO simulation or device run was performed. Actual input reads depend on connector wiring and real STM32 GPIO state. No electrical, board-level, or sampling-time claims are made. The author did not run an SDK build; independent reviewer owns source and SDK verification.
