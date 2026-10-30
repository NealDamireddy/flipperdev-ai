# Batch 044 revision 2

This immutable revision preserves all five candidate IDs and families. It removes checks for impossible `NULL` results after `furi_message_queue_alloc` and `furi_timer_alloc`; the pinned allocator routes allocation failure through `furi_check` and does not return `NULL`. No error-recovery branches were removed from APIs that can actually return status errors.

The restart row now tests start/restart command ordering followed by race-safe stop/flush. It drains and accepts zero or one correctly tagged completion record, because the one-shot callback may race the stop; it no longer requires exactly one callback to have occurred. All callback contexts remain live through `furi_timer_free`.

Candidate JSONL SHA-256: `467567831ad067d3b1a7dbdc42fa037a5081bbd35109555d8186ae9563628c46`. All five rows passed `RawCandidateSeed.model_validate`; source paths, file pairing, family binding, IDs, split, and verified native author session were retained. Pinned timer sources remain at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. No host timer simulation or SDK build was run.

At revision preparation the selected export was `export_auto_5edf09e5634541a6`, manifest SHA-256 `1ad67e89dc19b9df4cba6f98c8deab58295ac3ac0c84d64e7e5eb91bb1475a40`; registry SHA-256 was `1029850de7f20c333deeb13486929fd2f8269981c8ccc6bc97617f8c3a08061f`. Reviewer should stage against current progress.
