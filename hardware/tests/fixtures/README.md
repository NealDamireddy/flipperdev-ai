# Offline hardware fixtures

These two immutable fixtures were copied from historical hardware evidence when
the hardware harness became a separate Python project:

- `hw_verify_counter.fap`: `evidence/live_wrapper_build_v1/hw_verify_counter.fap`
  in the parent repository. Verification and recovery tests use its actual bytes
  without installing it on a device.
- `help.txt`: `evidence/live_reconnected_cli/help.txt` in the parent repository.
  Tests replay the captured CLI help reply against the bounded command parser.

The original historical evidence remains in the parent repository. These copies
allow source-distribution tests to run without that repository or FlipperDev.
