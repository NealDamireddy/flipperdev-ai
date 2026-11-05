# Flipper hardware backend

`Device(port, evidence_dir, timeout=5.0, *, fixture_roots=None)` owns one USB serial lease for the duration of its context. `port=None` selects a single discovered Flipper. If several devices are present, pass the selected port from `discover_devices()`. Device actions return JSON-serializable receipts with `status="ok"` or raise `HarnessError` with a code, message, and details. The lease requires a POSIX host with `lsof`, `flock`, and the serial exclusivity ioctl. A USB serial identity deduplicates callout, dial-in, and symlink aliases. The harness checks for owners before opening the serial port and again after applying OS exclusivity. Disconnect other clients, including qFlipper and Flipper Lab, before taking the lease.

The startup banner establishes a text CLI boundary. Diagnostics use an allowlist. Streaming logs require the firmware's activation text and end with Ctrl+C and a confirmed prompt. RPC begins at an observed prompt with the `start_rpc_session` echo followed by a matched binary ping and a protocol 0.25 version response. CLI resumes only after a matched RPC stop acknowledgment and a text prompt. A NUL wake after the stop acknowledgment lets the pinned firmware leave its blocking pipe receive. A failed transition falls back to DTR cleanup on lease exit.

The pinned firmware acknowledges RPC stop before setting its CLI close flag. A
NUL arriving in that interval can be consumed as an invalid protobuf message.
The backend sends one additional NUL if the exact CLI prompt is still absent
after 100 ms (or half the remaining timeout for short deadlines). It never
reissues STOP or accepts the decode-error reply as a CLI boundary. Transition
receipts record `nul_wake_retries` and raw bytes; exhausted transitions fail
closed. The original Pomodoro failure and recovery are preserved in
`evidence/pomodoro_live_v1` and `evidence/pomodoro_recovery_cleanup`.

One subsequent Pomodoro run observed silence after Ctrl+C during CLI log
cancellation. The cause is unresolved. The harness does not blindly resend
Ctrl+C: an extra interrupt after the shell resumes could produce a stale prompt.
It fails closed and preserves raw evidence instead. A fresh lease recovered in
both observed failed runs. This is not a guarantee for every disconnect.
Structured error receipts snapshot nested details so adding cleanup diagnostics
cannot create circular references that prevent JSON evidence from being written.

Screenshots start a temporary RPC screen stream, discard broadcasts ahead of the matching start acknowledgment, capture a complete 1,024-byte screen frame, and stop the stream. Framebuffer bytes are column bits within 8-row pages. The decoder produces black ink on a white background and applies the orientation declared in the frame. Key gestures send separate PRESS, SHORT or LONG, and RELEASE events, matching each command ID.

Input, install, and launch require the observed clean Official 1.5.1 build, commit prefix `9e810dc3`, API 88.2, and CLI and RPC protocol 0.25. Installation accepts ARM ELF32 FAPs with a valid V1 manifest, bounded to 8 MiB. Remote destinations are `/ext/apps/Tools/hw_verify_*.fap` and `/ext/apps/Tools/hardware_harness/*.fap` with simple ASCII names. Installation creates scoped parent directories if needed, writes at most 512 bytes per message under a single command ID, and checks the resulting remote MD5. The host SHA-256 identifies the input artifact. A failed continuous write may leave a partial file at the requested destination, recorded as unverified. Reinstalling replaces the file. A retry remains an explicit operation.

Launch checks that the loader is idle and starts the FAP with ordinary arguments via RPC. It matches the loader's observed application title against the verified FAP manifest before reporting success. For a previously installed FAP, the harness reads the bounded remote file and verifies its checksum to recover the manifest title. Cleanup compares the current loader title to the recorded manifest name before requesting exit. The loader can report an app title but cannot uniquely identify two apps with the same title through this CLI. For apps that need manual closure, the harness tries Back and checks the loader again. An app that stays open is a cleanup error. Keep operator input separate from an active harness scenario.

Receipts carry raw artifacts and SHA-256 hashes for text commands, logs, and screenshots. Session events capture CLI/RPC transitions, log coverage gaps, and cleanup outcomes. On context exit, the backend records separate RX and TX byte streams, capped at 24 MiB per direction with a dropped-byte count. Those streams can contain device identifiers and installed FAP contents. Retain or share them accordingly.

## Scoped fixture data

`list_fixture(path)`, `read_fixture(path)`, `write_new_fixture(path, bytes)`,
`remove_fixture_file(path, expected_sha256)` and `remove_fixture_directory(path)`
accept configured fixture roots and their validated descendants. The defaults are
`/ext/apps_data/hw_verify_coach_normal` and `/ext/apps_data/hw_verify_coach_failure`
for Coach Watch. Pass `fixture_roots=(root,)` to `Device` to replace those defaults.
An explicit tuple or list contains exact `/ext/apps_data/hw_verify_` paths with a
suffix of 1 to 54 ASCII letters, digits, or underscores. An empty collection
disables fixture access. Reads are limited to 64 KiB and listings to 128 entries.
Read receipts preserve bytes and SHA-256. One Coach Watch run reported a zero file
size during enumeration. A subsequent stat and read returned the complete
69-byte file. Use read receipts to verify content.

Mutations require the pinned firmware. Write-new checks absence, writes, and verifies
the bytes. File removal requires a regular file whose SHA-256 matches. Directory
removal requires a directory with an empty listing. Both send nonrecursive
deletes and verify absence. A directory already absent returns
`removed=False` and `verified_absent=True`. Callers must exclude concurrent
device-side writers during these operations because the firmware has no atomic
conditional write or delete. The Coach Watch experiment creates its fault while
idle and removes it while the app is paused after a failed save, with no
background writer. Fixture operations are available through the Python API.

## App cleanup

`uninstall(remote_path, expected_sha256)` removes an installed FAP in the existing
harness path allowlist. It requires the pinned firmware and an idle loader,
downloads the bounded regular file to verify SHA-256, deletes nonrecursively, and
checks absence. Already absent files are a successful no-op. It retains app data
and refuses changed bytes. As with fixture removal, callers must exclude concurrent
device-side filesystem writers; the protocol has no conditional delete.

## Source pins

- Firmware source at [Official 1.5.1 commit `9e810dc399e027e48ce07751df72168abbb19065`](https://github.com/flipperdevices/flipperzero-firmware/tree/9e810dc399e027e48ce07751df72168abbb19065). The implementation uses the CLI, RPC, loader, and FAP manifest behavior at this revision.
- Protocol schema at [protobuf gitlink `1c84fa48919cbb71d1cc65236fc0ee36740e24c6`](https://github.com/flipperdevices/flipperzero-protobuf/tree/1c84fa48919cbb71d1cc65236fc0ee36740e24c6). The minimal codec implements the required envelopes and storage, application, system, and GUI fields.
- See [CLI reference](CLI_REFERENCE.md) for retained device observations and the separate Momentum comparison. The original `evidence/cli_sources.json` inventory was removed during cleanup; the source pins above remain available.
