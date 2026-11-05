# Public Pomodoro required acceptance — November 5, 2026

The prior `codex/capability-checks` branch was reviewed and fast-forward merged
into `main` at `4405e692`, then pushed. Merge checks passed: 393 hardware tests
and 224 development-project offline tests; the independent reviewer also reran
the hardware suite. This campaign is on `codex/public-app-required-acceptance`.

## App and frozen contract

[Flipp Pomodoro](https://github.com/Th3Un1q3/flipp_pomodoro) is an MIT-licensed
public app with multiple scenes, editable settings, file persistence, and an
asynchronous timer. We used the previously built isolated fixture pinned to
upstream `f274d47cde1d376207d36039ff9111afc1c65330`, FAP SHA-256
`10f4bd38583def94efdd2e93458a8a219cf2d5dece90fa4ea9c3f5f109731e12`.
It changes app identity/settings location and suppresses global Dolphin deeds.
This run reused that trusted binary; it did not rebuild or modify upstream code.
Source, MIT license, patch, and build receipts are retained under
`hardware/experiments/flipp_pomodoro`.

A contract-author agent derived the v2 contract from source and prior pinned
expectations. A separate reviewer checked it before execution. The contract
was committed as `005247bc` before the device run and remained unchanged:
`a8ec2aa42957bd1a10f785ceb6b8e357df124d29f247c30a04b926163c05cc28`.
See [CONTRACT.md](CONTRACT.md) for the bindings and expected observations.

## Actual hardware outcome

- **PASS: all 48 steps and 16 assertions.**
- **Required acceptance PASS: all eight checks.**
- Optional lifecycle and settings persistence checks: PASS.
- Settings were increased from 25 to 26 minutes, saved as `1a051e01`,
  edited without saving, restored, and reloaded after restart.
- Required response on the final app instance changed the displayed focus
  value from 26 to 25 through a bound Left input. Controlled exit discarded
  that unsaved change; the persisted bytes still represented 26 minutes.
- Cleanup removed the exact test settings file, the empty test-data directory,
  and the verified installed FAP. Cleanup errors: none.
- Connection released; a fresh final probe confirmed the original device UID
  `7B99520127E18000`, pinned Official 1.5.1 / `9e810dc3`, and idle loader.

The standalone installed 0.7.0 wheel ran the durable job without model calls.
`package.json` records its SHA-256 and source equality. The job contains its
frozen specification/FAP, SQLite state, receipts, screenshots, raw serial data,
assertions and cleanup evidence. Absolute receipt paths reference this original
checkout; relative artifacts remain within the archived job.

The required policy and harness runtime were unchanged. This tests declared
settings behavior, not countdown accuracy, all timer phases, notification
behavior, energy use, or every possible UI state.

## Repeat

With this pinned firmware, the hardware package installed, and other USB clients
disconnected, run from the repository root using a new job directory:

```sh
flipper-hw validate hardware/cases/pomodoro.required.verify.json
flipper-hw job-create hardware/cases/pomodoro.required.verify.json --job-dir /tmp/pomodoro-required-new
flipper-hw job-run /tmp/pomodoro-required-new
```

The app and test-data paths must be absent before the run. The harness owns
installation, execution, evidence and bounded cleanup. Do not rerun into this
archived evidence directory.
