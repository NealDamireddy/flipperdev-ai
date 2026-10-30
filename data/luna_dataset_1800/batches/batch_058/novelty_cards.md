# Batch 058 speaker HAL novelty cards

All four rows are new source-grounded TRAIN synthesis cases in the registered `train_hal_speaker_owned_playback` family. They exercise lifecycle/control-flow contracts, not claims about sound production. The accepted export has no prior speaker-target rows.

- **`b058_train_speaker_acquire_fallback`**: on failed bounded acquire, leave pending application state intact and make no speaker calls or release; on success, play/stop/release under one lease. This targets the acquire contention branch.
- **`b058_train_speaker_validated_sequence`**: validate a complete bounded sequence before acquiring, then play each validated note under one lease with per-note stop and final release. This targets preflight plus resource lifetime across a sequence.
- **`b058_train_speaker_profile_transaction`**: commit a caller-selected profile only after frequency/volume validation; invalid updates preserve the prior profile and do not acquire the speaker. A valid committed profile then uses a single safe lease.
- **`b058_train_speaker_zero_volume_resume`**: within one owned lease, use zero volume as an explicit mute/stop, then call `start` again to resume; it avoids assuming `set_volume(positive)` restarts a stopped timer.
