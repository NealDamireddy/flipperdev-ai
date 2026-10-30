# Host pure-memory API oracle trials

This isolated host workspace compiles pinned Momentum implementations and runs bounded, pure-memory probes. It is not a firmware SDK build or device run.

## FlipperFormat cursor behavior

Run `build_and_run.sh`. The original pinned FlipperFormat parser, Stream, StringStream, FuriString, and exact Mlib gitlink sources are compiled. The probe writes one string at EOF, checks that `get_value_count` fails at EOF, rewinds, and confirms the count succeeds with one value. Output and full compile/link commands are in `logs/actual_mlib_build_and_run.log`.

## Accepted memory-only candidate apps

Run `python3 run_accepted_memory_apps.py`. It compiles and runs accepted standalone C answers from batch011 revision3, batch014 revision2, and the current batch015 release for at most five seconds each. Per-row status, answer/source hashes, linked library paths and hashes, stdout, and stderr are in `accepted_apps/report.json`. Of 32 rows, 31 passed; `b015_val_bit_08` failed one runtime assertion (`bit_lib_get_bits(frame, 3U, 10U) == 0x38DU`). The per-row report preserves its exact answer and source hashes.

## BitLib probes

`bit_lib_probe.c` calls the original pinned `lib/bit_lib/bit_lib.c` with the known six-bit prefix of `0x56`. It confirms the payload is `0x15`, the Always0 parity markers occupy positions 3 and 7, and flipping marker bit 3 causes parity validation to fail. See `logs/bit_lib_probe.log`.

`run_bit04_arbitration.py` compiles the exact original and revision-2 `b015_val_bit_04` candidate C answers (only a wrapper `main()` is added), each against the same pinned BitLib implementation with a five-second timeout. The original passes; revision 2 fails its parity assertion. Full source hashes and outputs are in `bit04_arbitration/report.json`.

`trial_manifest.json` records firmware and Mlib commits, source/license hashes, host shims, results, and limitations. The only shims are host platform definitions for otherwise unused storage APIs, assertions, common macros, and `furi.h`; FlipperFormat, Stream, StringStream, FuriString/Mlib, DateTime, and BitLib logic are pinned implementations. File-backed storage sections are dead-stripped. No hardware/UI behavior or broad parser/SDK equivalence is claimed.

## Reusable candidate gate

`run_memory_candidates.py --candidates INPUT.jsonl --output NEW_DIR` accepts either nested author rows (`seed`) or pipeline release rows, and can be narrowed with repeated `--candidate-id`. It explicitly reports unsupported task families; it runs only the listed pure-library groups and the isolated SceneManager state machine. Each selected source app gets its own compile/run result with a five-second execution limit. The output must be a new directory and includes the copied answer files, compiled library objects, command diagnostics, and hashes. These host results are evidence for independent review, not dataset acceptance.

The bit08 failure is source-explained: `bit_lib_get_bits` returns `uint8_t`, but the candidate asks it for a 10-bit value and compares against `0x38D`. The pinned header supplies `bit_lib_get_bits_16` for wider values, and its implementation combines shorter reads into a `uint16_t`. The candidate itself was not changed.


## Expanded pure-library run

`export_curated_017_r3_expanded_retry2/report.json` records a fresh run of every TRAIN row in export_curated_017_r3. The runner added actual pinned implementations for FuriString/Mlib, string buffers, argument parsing, integer parsing, hex, varint, CRC32 buffer, and path helpers. It records **124 passed, 2 runtime assertion failures, 76 unsupported**, with no compile failures or timeouts. `run_metadata.json` records input/report hashes, source hashes and licenses, host shims, per-family counts, and limitations.

Runtime failures requiring independent review: `b004_train_str_04` and `b005_train_args_01`. Mixed mutex, message-queue, and GUI families are explicitly unsupported. The previous FlipperFormat/BitLib/DateTime evidence and reports remain intact.

`reusable_runner_checks_expanded/` reruns the prior BitLib arbitration with the updated runner: original `b015_val_bit_04` passed, its revision 2 failed, original `b015_val_bit_08` failed, and accepted revision 3 `b015_val_bit_08` passed.


## SceneManager state machine

`scene_manager_support/probe_candidate.jsonl` exercises the exported SceneManager API through `run_memory_candidates.py`. The runner compiles the actual pinned `applications/services/gui/scene_manager.c`, not a replacement implementation. The focused probe checks handler order for push/back/search transitions, custom and tick event routing, the prioritized previous-scene search, explicit state initialization/restoration, the root-retaining switch-to-another behavior, and the fact that `scene_manager_stop()` calls the current exit handler without clearing the current stack entry.

Each SceneManager result includes hashes for private `scene_manager_i.h` and the exact Mlib gitlink commit and `m-array.h`/`m-core.h` hashes. No allocator behavior is substituted for SceneManager or Mlib; GUI rendering, ViewDispatcher behavior, RTOS, and hardware remain unsupported. The recorded probe and regression runs live in `scene_manager_support/`.
