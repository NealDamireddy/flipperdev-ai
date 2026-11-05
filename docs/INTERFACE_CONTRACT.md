# Implementation contract

Independent project: `hardware/`; package: `flipper_hardware`, Python 3.11–3.13. CLI: `flipper-hw`, plus `python -m flipper_hardware`. Runtime pyserial/Pillow; no model endpoint or original-project import. Host prepares device fixtures and performs live tests. All other agents use mock transports.

Recommended modules (implementer may simplify without changing capability scope):
- transport.py: serial port discovery, same-device cross-process lease and owner probe, bounded raw I/O, deterministic DTR/session close.
- device.py: CLI session, allowed structured diagnostic methods, log capture, loader, upload. Do not expose arbitrary user string interpolation to loader/storage command syntax.
- rpc.py: length-delimited protobuf subset or pinned generated bindings; command-ID response dispatch, async screen broadcasts, bounded sizes and timeouts. Start session from observed CLI prompt, stop session gracefully. Raw bytes cannot cross mode boundaries.
- runner.py: JSON scenario execution with strict schema, step-specific args, assertion outcomes and raw evidence files. A completed action is not a passed assertion; keep PASS/FAIL/ERROR separate.
- __main__.py/cli.py: discover, probe, logs, screenshot, run-case, build (bounded uFBT subprocess), install/launch, with JSON stdout and nonzero exit status on failure.

A scenario holds one device lease for its complete sequence. A root test runner may use the same session to move between CLI and RPC, with explicit captured gaps in logging. Initial live acceptance prioritizes read-only probe, screenshot, and Counter fixture; no device reset/update needed. No concurrent device access by workers.

Counter fixture: examples/counter_app. It starts count0, each short OK increments to max8, other short keys leave count unchanged, Back exits. Count is externally observable by filled cells at x=9+15*i,y=40, i=0..7; y36 border and y32 background offer contrast checks. Independent oracle lives in tests/test_acceptance_independent.py. A fixture compile alone is not behavior verification.

Evidence requirements: source/FAP SHA256 on build/install, observed device identity, original JSON case SHA256, wall and monotonic times, command/status/raw artifact hashes, error and timeout details, connection state before/after, capture gaps. No tests means not_run, not pass. Logs without assertions are observations.

Primary documentation: https://docs.flipper.net/zero/development/cli . Be explicit about firmware differences; mainline docs input PRESS/SHORT/RELEASE versus pinned Momentum CLI self-wrapping SHORT. Direct RPC PRESS/SHORT/RELEASE is verified in both source trees and preferred for UI scenarios. Releasing a key after partial failure is best effort and cannot mask original error.

Fixture tests must cover partial/coalesced frames, asynchronous stale frames before ACK, wrong command IDs, failed CLI prompts/loader errors, path control characters, busy ownership, timeout cleanup, malformed scenarios and assertion failures. No SDK download or installation should occur implicitly on importing or using read-only tools.
