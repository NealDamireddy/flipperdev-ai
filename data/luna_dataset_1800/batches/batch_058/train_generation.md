# Batch 058 authoring report

Four TRAIN synthesis candidates were authored in `train_hal_speaker_owned_playback`. Candidate JSONL SHA-256: `d321ea5b21df96c079f70414de22e4a61680c37767f76571f5ef5299be161895`.

## Coverage and source contract

The four scenarios cover distinct control-flow behaviors: failed-acquire state preservation, complete cue validation before a sequence lease, atomic caller profile replacement before acquire, and zero-volume mute followed by an explicit `start` to resume. Each rejects invalid frequency/volume with bounded comparisons; sequence/profile checks reject NaN and infinities. Successful acquire paths stop playback and release once. Failed acquire paths make no speaker call or release. Candidate code does not call private init/deinit or manipulate the internal speaker GPIO.

All rows passed `RawCandidateSeed.model_validate`, candidate-ID uniqueness, split/family, FAM/entry-point correspondence, and source hash checks. Source binding is `targets/furi_hal_include/furi_hal_speaker.h` and `targets/f7/furi_hal/furi_hal_speaker.c` at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. The latest selected export at authoring time was `export_auto_6da0a8c2c0224976` (489 accepted; manifest SHA-256 `32c534ca38c96264a775be70d42b44203f011128e02822233ad03aebf180a8b5`). Family registry SHA-256: `456188f0017498e2ba0afa578d9df9e21cc3783aface29da7eaaf3ab4b15c24d`.

Native author metadata is `gpt-6-luna`, medium effort, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`.

## Verification limits

No host or device simulation was used. The HAL depends on real speaker ownership, timer, power, and GPIO resources. The candidates make no acoustic, measured-frequency, loudness, or timing claims. The author did not run an SDK build; independent reviewer owns SDK and source-contract verification.
