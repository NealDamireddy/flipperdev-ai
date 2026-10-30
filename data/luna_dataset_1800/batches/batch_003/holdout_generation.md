# Batch 003 compiler-error repair candidates

Authored natively with gpt-6-luna, medium effort, session `01a1894c-d5ec-71e3-b62a-5a5886052e9c`. This batch contains one compiler-error repair task for each of the ten accepted holdout parents from batch 001: five validation semaphore programs and five test event-flag programs.

Each row preserves the accepted parent’s exact correct `application.fam` and `main.c`, family, source paths, split, pinned commit, blob IDs, source hashes, license, and pin version. The task seed uses bucket A and `compiler_error_repair`. Its `initial_broken_files` contains the full app with exactly one introduced SDK-facing defect in `main.c`; `application.fam` is the unchanged complete parent file. Top-level `parent_candidate_id` and `transformation_description` identify lineage and the one change.

## Defect coverage

- Semaphore parents: omitted accessor argument; omitted acquire timeout; excess release timeout; nonexistent SDK header path; nonexistent status enum.
- Event flag parents: nonexistent option enum; omitted wait timeout; nonexistent handle type; omitted wait timeout; excess clear argument.

The errors are grounded in the pinned public declarations: semaphore acquire takes instance and timeout, release/get-count take one instance, event-flag wait takes four arguments, clear takes two, and the public type is `FuriEventFlag`. The enum names are taken from the pinned `base.h`. These are repair candidates only; no compile, self-acceptance, or model API run was performed. Independent review should check that each broken app fails compilation and that its unmodified accepted answer passes.
