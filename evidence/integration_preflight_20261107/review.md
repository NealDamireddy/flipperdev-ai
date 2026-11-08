# Integration readiness review — November 7, 2026

Reviewed the pending Studio firmware-profile changes against base `096d2251` on
`main`. The existing changes add explicit Momentum/Official targets, preserve a
parent run's target, bind artifacts to SDK receipts, check FAP metadata, and
reconstruct Official SDK build scripts from the pinned archive. Regression checks
cover SDK tampering, substituted Python bytecode, download receipt mismatches,
follow-up target preservation, and browser polling preserving target selection.
No blocking defect was found in the reviewed change. Cleanup restored the class
docstring and removed redundant Momentum-only metadata handling in header reads.
No package merge or broad restructuring was necessary.

## Verification

- Root `make test-offline`: **298 passed, 74 deselected**.
- Hardware `make test-offline`: **511 passed** (fake transports; no device writes).
- With `FLIPPER_OFFICIAL_UFBT_STATE_DIR` pointing to the existing provisioned
  `/Users/nealdamireddy/Documents/ChatGPT/flipper-hardware-harness/.local/ufbt`:
  `.venv/bin/python -m pytest -q tests/test_build_profiles.py tests/test_studio.py tests/test_studio_ui.py tests/test_workbench_tools.py --basetemp=.local/integration-review-20261107`:
  **68 passed**, including real Momentum and Official builds and replayed Studio
  workers. Local build receipts remain under that ignored basetemp directory.
- After header-read cleanup:
  `.venv/bin/python -m pytest -q tests/test_workbench_tools.py -m 'not ufbt'`:
  **54 passed**.
- `git diff --check`: passed.

No live model requests, paid cloud session, firmware installation or device app
installation were needed. Replayed workers do not establish a live browser/cloud
acceptance result. SDK/toolchain trust limitations remain as documented.

## Attached device

Read-only command, from `hardware/`:

```sh
.venv/bin/python -m flipper_hardware probe \
  --port /dev/cu.usbmodemflip_Risamipl1 \
  --evidence-dir ../evidence/integration_preflight_20261107/device
```

The probe occurred November 7 at 8:06 p.m. America/New_York (November 8 UTC in
raw timestamps). It observed Official **1.5.1**, clean commit **9e810dc3**, API
**88.2**, hardware target **7**, and reported protobuf **0.25**. Applying the
existing `require_pinned_profile` function to the captured identity passed;
[firmware_gate.json](firmware_gate.json) records the result. The earlier firmware
mismatch is resolved without any policy change.

[device/operation.json](device/operation.json) and adjacent raw serial artifacts
retain the observation. Passport was running, was left untouched, and the serial
lease was released without cleanup errors. This establishes firmware eligibility,
not an idle loader, an RPC handshake, or capability/application acceptance.
