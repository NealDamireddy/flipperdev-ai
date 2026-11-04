# Device CLI reference for the hardware harness

This reference covers the Flipper Zero **device CLI** used over USB serial. The current deployment target is the reconnected device observed running Official firmware 1.5.1, commit `9e810dc399e027e48ce07751df72168abbb19065`, API 88.2, protobuf 0.25. The raw observation is [`evidence/live_reconnected_cli/info.txt`](../evidence/live_reconnected_cli/info.txt), with command receipts alongside it. Firmware behavior is checked against the exact official commit and protobuf submodule pin recorded in [`evidence/cli_sources.json`](../evidence/cli_sources.json). Momentum commit [`d3f89dfe2ef6b01839201598e9be1590cba80322`](https://github.com/Next-Flip/Momentum-Firmware/tree/d3f89dfe2ef6b01839201598e9be1590cba80322) remains a comparison only. The official command reference is [Flipper Zero CLI documentation](https://docs.flipper.net/zero/development/cli).

## Connection and ownership

- Claim one device and its transport for a complete scenario. The brief requires a device lease, lock, busy-owner protection, bounded operations, and cleanup. Do not have qFlipper, Flipper Lab, a second CLI client, or RPC share the same serial port during the lease.
- The device CLI is a text command interpreter running on the Flipper. `help` (or `?`) prints commands advertised by the firmware. Treat output as text evidence; parse only fields the harness explicitly supports, and retain raw bytes/text.
- `qFlipper` is the desktop manager. Its own packaged `qFlipper-cli` is a host-side program for desktop-app operations, not the Flipper device CLI and not a substitute for sending `help`, `info`, or `loader` to the device.
- `start_rpc_session` changes the device serial stream from CLI text to protobuf RPC framing. The caller owns the RPC session and must close it and release the transport. Do not issue CLI text commands while in RPC mode. On USB, the pinned implementation locks USB while the RPC session is active and releases that lock after session termination.
- Keep timeout and capture bounds in the harness: command deadline, maximum bytes, log duration, cancellation behavior, and cleanup on timeout/disconnect. The firmware does not provide a universal timeout for every interactive command.

## Commands and expected observations

Use these as harness-level operations for the observed Official 1.5.1 device; send one command at a time and preserve the raw response. The live `help`, `info device`, `free`, and `loader info` outputs are captured in `evidence/live_reconnected_cli/`. In that probe, `loader info` reported that the built-in `Storage` application was running; record existing state and never close an app unless the scenario started it and owns its cleanup. Other firmware builds can differ, so discover with `help` and report unsupported commands instead of assuming output.

| Operation | Device CLI command | Expected behavior / evidence |
| --- | --- | --- |
| Discover commands | `help` (or `?`) | Lists available command names. Official docs describe these as aliases. The list is firmware-dependent. |
| Device identity | `info device` | Prints device information as human-readable key/value lines. `device_info` is an obsolete alias for the `info device` command, and `!` is also an alias. Do not depend on fixed field ordering or exact labels across builds. |
| Heap snapshot | `free` | Prints free, total, minimum-free heap sizes and largest free heap block, plus pool figures in the pinned source. Capture before/after as a measurement, not as proof of app correctness. |
| Heap block snapshot | `free_blocks` | Prints allocator free blocks and sizes to help estimate fragmentation. Output can be large; enforce a byte limit. |
| Thread snapshot | `top` | Repeatedly lists running threads/resource information. It is a live command; stop with Ctrl+C and bound duration and output. |
| Current app | `loader info` | Prints `No application is running` or identifies the running application. |
| Launch app | `loader open <application_name>` | Requests that named app/script be launched. Firmware prints an error on failure; successful command return alone is not an app assertion. Follow with `loader info` and the scenario’s explicit observable checks. |
| Close app | `loader close` | Requests exit of current app, then reports no running app, a close request, or that manual closure is needed. It can fail to close an app that does not honor exit. |
| Inject key event | `input send <key> <type>` | Keys: `up`, `down`, `left`, `right`, `back`, `ok`; types: `press`, `release`, `short`, `long`. See sequence note below. |
| Observe input | `input dump` | Streams pressed input events until Ctrl+C; keep duration and bytes bounded. |
| System/app logs | `log debug` | Streams debug and higher-severity log messages and can affect performance. Preserve raw lines and timestamps where available. Stop with Ctrl+C; enforce an independent deadline and send Ctrl+C during cleanup. |
| Enter RPC | `start_rpc_session` | Switches this serial connection to protobuf mode. It does not behave like a normal text command with a textual success response. Only call after CLI work is done and the transport is exclusively held for RPC. |

`free`, `free_blocks`, `top`, `input dump`, and `log` may stream or produce variable-length output. The harness should not wait for a prompt indefinitely: command-specific capture limits, cancellation and cleanup are acceptance requirements.

### Button event sequence: Official target and Momentum comparison

For the observed Official 1.5.1 target, `input send <key> <type>` publishes the specified event as-is. A logical short gesture therefore uses the official sequence: `press`, `short`, `release`; a long gesture uses `press`, `long`, `release`. The pinned RPC GUI input request also publishes one specified key/type per protobuf request and maintains software event sequence metadata; send the explicit press, short/long, release sequence and match each reply by command ID. Session teardown releases keys that were left pressed.

Momentum differs: at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, `input send <key> short` itself wraps the short event with press and release, and long is wrapped likewise. Sending the official three-command sequence to that Momentum CLI would duplicate wrapping. The RPC GUI sends requested key/type events individually on both firmware lines; Momentum additionally registers an ASCII event RPC, while Official 1.5.1's pinned protocol does not define that RPC. Official and Momentum storage RPC both use 512-byte write chunks, same-command continuous writes, and create-always semantics; their inspected RPC storage implementations differ in maximum filename-length handling (Official 255 vs Momentum 254). Use the Official 1.5.1 protocol pin for this target. Keep Momentum behavior as comparison only; do not apply its CLI shortcut to Official.

## File transfer: CLI limits and RPC upload

The official device-CLI reference has **no `storage upload` command**. It documents `storage write` for text entered interactively and `storage write_chunk` for a specified number of bytes (1–512); both append to a device path beginning `/int` or `/ext`. `storage write` is unsuitable as a generic binary file upload interface. Do not invent an `upload` CLI command or describe `storage write` as replacing a file.

For a binary upload in the harness, use the Storage service in protobuf RPC mode: send a sequence of `storage_write_request` messages with the same `command_id` and destination `path`, each carrying up to 512 data bytes; set `has_next` while more chunks follow and clear it for the final chunk. The pinned implementation opens the destination with create-always semantics on the first chunk, so this replaces/truncates an existing destination. The final response carries status for the continuous command; match it by `command_id`. Verify the final destination with RPC stat/read or a content hash. Keep this as a concrete checklist item, not a claimed feature, until implemented.

## Implementation checklist for this harness

- [ ] Discover the selected serial device and claim it under one lease; refuse a busy/unknown owner.
- [ ] Run bounded `help`, `info device`, `free`, `free_blocks`, and `loader info`; retain raw output, parsed fields, timestamps, and command status separately.
- [ ] For `top`, `input dump`, and `log debug`, enforce a deadline and max bytes, cancel with Ctrl+C, and close/release cleanly even on errors. Record that debug logging may affect performance.
- [ ] Launch only a caller-selected test app via `loader open`; assert expected app state/output independently; attempt `loader close` during scenario cleanup and record failure honestly.
- [ ] On the observed Official 1.5.1 CLI, send the documented three-event sequence for short/long gestures; for RPC GUI, send one `gui_send_input_event_request` per event with a press/release pair and short/long between them. Do not apply Momentum's wrapping shortcut to Official firmware.
- [ ] For file installation, use RPC `storage_write_request` continuous-command chunks with one command ID, `has_next` framing, ≤512-byte payloads, create-always destination semantics, and final status checking; constrain destination to this project's app/test paths and verify after write. Do not implement a fictional `storage upload` text command.
- [ ] Enter `start_rpc_session` only after ending CLI use; switch the decoder to bounded protobuf framing and never mix text CLI writes with RPC traffic. Close the RPC session before relinquishing the lease.
- [ ] Keep qFlipper/Flipper Lab and every other serial client disconnected from the device for the whole scenario.

## Source notes

The source inventory, exact firmware and protobuf pins, retrieval date, and concise evidence notes are recorded in [`evidence/cli_sources.json`](../evidence/cli_sources.json). Official firmware links use an immutable commit, not a moving branch. The Momentum source is retained only to document the implementation difference.
