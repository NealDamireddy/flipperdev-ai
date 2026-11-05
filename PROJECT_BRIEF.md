# Standalone Flipper hardware verification harness

Historical hardware assignment brief. The independent implementation now lives in `hardware/`, with its own packaging, dependencies, environment and tests; see [hardware setup](docs/HARDWARE.md#setup). Paths and ownership notes below describe the original assignment.

Build a model-independent Python package that owns a single device connection, exposes structured tools, records raw and parsed evidence, and executes declarative hardware test cases with explicit assertions. This is separate from FlipperDev AI: no imports, runtime dependencies, or writes to the original project. Public firmware sources may be read as reference. No training-data work.

Initial acceptance:
- discover/claim device with lock + busy-owner protection, bounded CLI command and log capture, explicit cleanup;
- official CLI documentation grounded commands: help, info/device_info, free, free_blocks, loader info/open/close, input, log;
- direct RPC screenshot and button input using pinned protocol definitions with bounded framing and command IDs; CLI and RPC modes must not mix;
- JSON case runner, pass/fail/error results, expected-output assertions, artifact hashes and timestamps, replay-friendly fixtures;
- bounded build/install/launch interfaces, with actual app provenance and honest verification states;
- offline transport/runner tests and read-only live probe/screenshot, plus a small deterministic test app if feasible;
- independent adversarial reviewer validates tests and receipts. Hardware operations are host-only during implementation to avoid conflicting connections.

Use a device lease that spans a full scenario; never concurrently use qFlipper, Flipper Lab, CLI scripts and RPC on one port. No automatic firmware update, reset, unrelated file deletion, radio transmission or unrelated-device interaction. Test deployments target only this project's app/test paths. No API keys or LLM service needed; any agent may invoke Python/CLI JSON interface.

Paths owned by host: PROJECT_BRIEF.md, evidence/live_*, examples/counter_app/, top-level acceptance summary. Other ownership assigned in worker messages. Preserve others' work.
