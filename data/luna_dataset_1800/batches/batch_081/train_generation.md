# Batch 081 authoring report

Candidate JSONL SHA-256: `dce9bdf2b3c613b913f3adfd83b4d9e72992ece018fa269eb4b84546174b6c56`. Three complete TRAIN apps were authored from the newly registered app-owned record lifecycle family.

## Novelty cards

1. `b081_train_record_single_lease_lifecycle` demonstrates the basic app-private publish/open/read/close/destroy sequence with a collision guard and caller-owned payload cleanup. No current selected app targets these record operations.
2. `b081_train_record_balanced_nested_leases` opens the same published payload twice on one thread, verifies destroy refusal with two holders and after one close, then destroys only after the second balanced close. This makes holder-count teardown observable; it is not a second-name/payload variant.
3. `b081_train_record_destroy_recreate_generation` closes and destroys generation 1 before freeing its payload, then recreates the same private name with generation 2 and verifies the fresh payload. This tests the lifecycle boundary and ownership transition, not simultaneous record names.

## Source grounding and limitations

All rows bind only `furi/core/record.h` and `furi/core/record.c` at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. Source hashes match `train_app_owned_record_lifecycle` registration and `train_record_api_eligibility_v1.json`. Every name is an app-prefixed private name. Applications check for a pre-existing name and return without opening or changing it; the exclusive-name precondition excludes concurrent registry mutation. Publish always precedes open; each same-thread open is closed once; payload memory remains caller-owned and is freed only after successful destroy. No internal `furi_record_init`, system records, concurrent operations, arbitrary waiter behavior, or recoverable allocation-null branches are used.

RawCandidateSeed validation passed 3/3 and IDs are unique. Native generator metadata is gpt-6-luna medium, `native_agent_authored`, session `01a1894c-a0f5-72f0-a65a-ce26afdba55a`. The pinned record implementation depends on real RTOS and MLib behavior; no mocked host test or device execution is claimed. Firmware SDK build and independent source/lifecycle review are pending with reviewer. Selection snapshot at authoring: export `export_auto_22254588c7dc17d0`, accepted `535`.
