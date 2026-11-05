# Independent acceptance review

> Historical evidence notice (November 5, 2026): repository cleanup removed some raw captures, run reports, receipts and build/distribution artifacts linked below. These links and findings describe the original review, not files currently available in this checkout. Retained summaries alone cannot reproduce or independently re-audit the original physical-device acceptance. Inspect the hardware branch before cleanup at `a820a7e2^2` (for example, `git show a820a7e2^2:evidence/path/to/report.json`) for omitted artifacts; a new live run is required to establish current device behavior.

**Final disposition: ready for lead acceptance for the pinned Official 1.5.1 target and counter fixture.** The post-fix live run passed all 14 assertions and the final offline suite passed 90 tests.

The review uses the project brief as its baseline. Checks start pending and are updated with observed outcomes. All device I/O in this review uses simulated transports or recorded evidence. Live operations belong to the host.

| Area | Acceptance check |
| --- | --- |
| Exclusive lease | A contender for the same canonical port fails before opening the transport. An external busy result is surfaced without retrying around ownership. The scenario retains the lease across steps, including mode changes. Exceptions release ownership. |
| CLI command completion | Only a complete response can pass. Missing prompt, stalled read, device error text, and malformed input cannot become successful replies. Logs and raw evidence stay bounded. |
| CLI log and mode cleanup | Send Ctrl+C on log completion and on an interrupted or failed capture when the connection remains writable. Drain or re-establish the command boundary before reuse. After entering RPC, never send CLI command bytes over the active RPC transport. |
| RPC framing | Bound delimiter and payload reads, including partial, oversized, malformed, and truncated messages. Surface non-OK status on a matching request ID. A valid response belonging to another request cannot complete the active request. |
| RPC screenshot | An unsolicited screen frame has its own protocol identity. A stale frame already queued before the capture request cannot satisfy a fresh screenshot. Require valid dimensions, orientation, and payload size before rendering. |
| RPC input | Emit the required button events in order, await the corresponding responses, and attempt release on partial failure when the connection remains usable. Do not report success when any required event fails. |
| Scenario validation | Validate the complete scenario before effects. Reject unknown fields, wrong types, invalid values, and assertions without a real supported predicate. Reject malformed JSON and ambiguous duplicate keys. |
| Scenario result semantics | Exercise a passing predicate, a failing predicate, and an operation error. Match against the intended output or typed field, with no implied success from an absent predicate. Validate the full result and exit status through a normal entry point where available. |
| Artifacts and replay | Verify stored SHA-256 digests against bytes on disk, timestamps and run-to-artifact relationships, raw-versus-parsed attribution, and failure receipts. Ensure evidence paths remain inside the run directory. |
| Build/install/launch | Subprocesses are bounded and their actual exit or timeout is reflected. Device-side deployment targets only project test paths. Verification is explicitly linked to evidence of a specific build and artifact, with separate claims for build, transfer, launch, and behavior. |
| Standalone boundary | Verify package discovery and imports in its own environment. Check the source and packaging for original-project runtime dependencies. Inspect recorded live results separately from simulated coverage. |

## Initial observations before implementation

- Ran `.venv/bin/python -m pytest -q tests/test_acceptance_independent.py` before implementation was available. Six PNG oracle tests passed. Synthetic fixtures cover counts 0, 1, 2, and 8, plus rejection of a scrambled equal-count pattern, a blank image, and a stale prior count. Device operation checks remain pending implementation.
- Host initial CLI receipt records zero-byte responses and no prompts. It provides connection-failure evidence and no successful command execution.

## Fixture and protocol source inspection

- `examples/counter_app/counter.c` draws eight ten-pixel cells whose centers are at `(9 + 15 × i, 40)` for indices 0–7. The center is clear for outline cells and set for filled cells. An independent assertion should verify every center, including negative controls. A count alone could accept a scrambled row. The source starts at zero, increments on OK short events, saturates at eight, and exits on Back short events. This is source evidence only. A build and a matching device screenshot must establish the deployed behavior.
- Momentum firmware revision `d3f89dfe2ef6b01839201598e9be1590cba80322` and stock firmware revision `66613d2b46e4aa533aeaf8181d2a1e6566616a4e` publish SHORT before RELEASE in `applications/services/input/input.c`. The GUI discards noncomplementary input while the key is unpressed. The relevant expected RPC sequence is PRESS, SHORT or LONG, then RELEASE.
- The inspected Momentum `rpc_gui.c` sends the start-stream acknowledgment before registering the GUI frame callback. A matching start acknowledgment can serve as a freshness boundary. The captured frame should have broadcast ID zero, follow that boundary, and contain the expected framebuffer bytes.
- Independently hashed the local Momentum SDK archive. Its digest matches `evidence/toolchain_reference.json` (`238db260ee7e8f6e9a79dd1c760e07a832351a7d92d896b4cb19082f8548b2c1`). Inspected the generated counter FAP with the SDK's `arm-none-eabi-readelf`. It is a 3,096-byte ARM relocatable ELF with a `.fapmeta` section and the expected global `hw_verify_counter_app` function. Its SHA-256 was `34e614c087a6b9399a693a6866de825c3764135a103bf2d7ef8772f7f8031708` at inspection. This verifies local artifact identity and shape. Transfer, launch, and behavior still require separate evidence.

## Reconnected live CLI and official fixture build

- The host's read-only capture after USB replug established a working CLI connection. Independently verified byte counts, SHA-256 digests, and terminal prompts for the five raw captures in `evidence/live_reconnected_cli`. The device reports Official firmware 1.5.1, commit `9e810dc3`, target 7, API 88.2, and protobuf 0.25. The earlier zero-byte capture documents the pre-replug failure.
- The debug log artifact contains the firmware's logging header and an ending CLI prompt. Its digest matches the receipt. The corrected receipt records 104 capture bytes and five cleanup bytes. Independently verified the cleanup suffix and all 109 bytes against the receipt digest. The artifact contains no application log events.
- For the official SDK rebuild, independently verified the SDK archive, both fixture sources, and the 3,096-byte FAP against `evidence/live_fixture_build_official/receipt.json`. The SDK archive's API symbols and the build's APPCHK both report API 88.2. The packed FAP metadata independently decodes to API minor 2, major 88, target 7, and the ELF contains the expected entry symbol. These results supersede the Momentum API 87.1 build for this device. The official FAP's SHA-256 is `6081912d1f4d102e0fb103da477c8948b5105178aee8fb06e1a73e008f72a8d2`. Its transfer, launch, and screen behavior remain unverified.

## Independent regression work

The reconnected `loader info` reports that built-in Storage was already running. A launch attempt must preserve this pre-existing app and refuse unsafe replacement. Test cases should also distinguish an acknowledged RPC request from screen changes or verified application behavior, and distinguish a scenario with zero assertions from PASS.

### Implementation checkpoint before final fixes

- Ran `.venv/bin/python -m pytest -q tests/test_acceptance_independent.py tests/test_review_regressions.py`. All 45 independent checks passed. Ran `.venv/bin/python -m pytest -q` against the combined working tree. All 88 tests passed in 2.24 seconds.
- Independent regressions reproduced three defects before corrections. A missing owner probe reached the serial constructor. An empty log capture was reported successful after Ctrl+C restored a prompt. An evidence write failure during handshake timeout left the lease open. All three now pass against the corrected backend.
- The independent suite also covers alias exclusivity with real local flock and mock serial, external owner rejection, partial and coalesced wire reads, wrong IDs and malformed framing, fresh broadcast selection, error ACKs, early upload abort and repeated failed-ID cleanup, CLI/RPC transition isolation, Ctrl+C on log read failure, gesture release after a failed short event, and ownership checks before and after launch.
- Scenario checks establish validation of all steps before device claim, rejection of ambiguous JSON and empty predicates, distinct PASS/FAIL/ERROR/OBSERVATION outcomes, normal CLI exit status for invalid cases, original JSON and raw artifact hashes, and build failure/timeout without stale FAP reuse.
- Two runner edge cases were still open at this inspection. Same-directory concurrent invocations can both observe an empty directory before either writes. A later local install step with ELF magic and an invalid manifest can pass runner preflight and fail after preceding actions. The backend validates the full FAP before uploading. The scenario builder received both findings.

### Hardware receipts before successful fixture transfer

- For `live_backend_probe_v2`, independently verified the PNG and 1,024-byte framebuffer hashes, decoded the framebuffer's page and bit ordering, and compared all 8,192 pixels with the PNG. The dimensions and orientation are 128×64 and horizontal. The session receipt records no cleanup errors.
- Verified `live_wrapper_build_v1` source hashes, source manifest, build log, FAP, and SDK state, components, and API manifest digests. The wrapper produced FAP SHA-256 `0002ef9689bb029cf1df716a442cdd6a127e3aba2f1faecde43692933696d888` and correctly reported `BUILT` with verification `not_run`. This is a distinct build artifact from the earlier direct official SDK build.
- Verified both install attempts' raw artifact hashes. Independent decode of `live_install_v1` shows six 512-byte continuous write chunks and one final 24-byte chunk. All seven use command ID 3, write field 11, and the same path. The captured replies both use ID 3 and status 7 (`ERROR_STORAGE_NOT_EXIST`), consistent with an absent destination directory. The source resets the continuous write on error, allowing duplicate failures for queued chunks. The capture cannot identify the missing path component. `live_install_v2` stops at the CLI info timeout before a transfer.
- Live transfer, fixture launch, and counter behavior remain pending the host's next USB reconnect and run.

## Live fixture acceptance

- Independently verified all six artifacts listed in `live_install_v3/operation.json` and all 47 artifacts listed in `live_counter_v1/report.json`. The manifests cover each run's saved files apart from the enclosing receipt. The raw wire captures report zero dropped bytes. Both runs report release with no cleanup errors.
- Independently decoded the live installation wire and reconstructed the exact 3,096-byte FAP from seven upload chunks. The successful write acknowledgment matches the upload command ID. The installed MD5 `c3ee5b5581ff26b396b042098d3bee5a` matches the locally recomputed MD5. Independently reconstructed both pre-launch remote downloads from the scenario wire and compared their complete bytes with the wrapper build, whose SHA-256 is `0002ef9689bb029cf1df716a442cdd6a127e3aba2f1faecde43692933696d888`. Both launch requests target the installed path, and the loader identifies the running app as `HW Verify Counter`.
- Independently matched 36 input requests to successful ACKs. Every short gesture uses PRESS, SHORT, then RELEASE. Each of the 12 saved raw screenshots matches the first valid screen broadcast after its matching start ACK. The standalone pixel oracle passed all 12 PNGs, and all 98,304 PNG pixels matched the independently decoded framebuffers. The observed counts were 0, 1, 2, 3, 4, 5, 5 after Up, 6, 7, 8, 8 after the ninth OK, and 0 after relaunch. Both Back exits returned to an idle loader with a CLI prompt. The runner recorded 14 passed assertions and a PASS.
- Verified the separate `live_harness_logs_v1` artifact hashes. The receipt shows that the debug stream started, Ctrl+C restored the CLI prompt, and cleanup completed. The stream contains the firmware logging header and no application log events. CLI streaming was verified in its own interval, with CLI log gaps during RPC screen and input work.

## Final offline closure

The runner now atomically reserves each evidence directory until report writing and checks the full bounded FAP manifest before claiming a device. Independently ran the two focused regressions and the full suite. Both focused tests passed, and the full suite passed 90 tests in 2.14 seconds. This review covers the pinned Official 1.5.1 target and the counter fixture on the observed device.

The host repeated the complete live counter scenario after runner fix commit `733c555`. Independently verified the [final receipt](live_counter_final/report.json), all 47 artifact sizes and hashes, all 12 screenshots with the standalone oracle and 98,304 framebuffer pixel comparisons, and both idle loader responses. All 14 assertions passed, both launches reported the installed FAP's MD5, the connection was released, and no wire bytes were dropped. The final receipt SHA-256 is `36aa5de75d906b20414a560f92b9f4d756563b98d20b7752d9886b1ba7b6b4b5`. Offline and live evidence are ready for lead acceptance.
