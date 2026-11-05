# Independent public-app required acceptance review

Reviewed November 5, 2026 by a separate evidence-audit agent. The reviewer did
not operate USB, build or install the app, modify the behavior contract, invoke
a reasoning backend, or perform Git mutations.

## Merge review

The previous `codex/capability-checks` branch was reviewed against `origin/main`
before the host merged it. No merge blocker was found. The review inspected
separate Python package dependencies, wheel entry points, CI jobs, checkout and
installed-package path handling, required-policy evaluation, and job/controller
verdict propagation. The reviewer independently reran all **393 hardware tests**,
which passed in 15.04 seconds, and verified the branch diff passed whitespace
checks. The host additionally reported **224 development tests passed**. Earlier
installed-wheel isolation and live Counter evidence were considered supporting
evidence, not substitutes for the current public-app run.

## Contract preflight

The selected artifact is the pinned public Flipp Pomodoro snapshot with the
existing isolated app identity, settings namespace, and Dolphin-side-effect
patch. It is an adapted public application. The v2 specification retains the
existing settings save, discard, and persistence assertions. Required readiness,
response, and exit bind to its second app instance: relaunch, observe the saved
26-minute focus setting, press Left once to edit it to 25, observe changed glyph
pixels, then explicitly close the owned app and observe idle.

This contract was reviewed before hardware execution. The source config view
changes the selected Focus row on Left/Right, OK saves settings, and Back returns
without saving. Consequently the final unsaved 26→25 edit should not change the
persisted bytes `1a051e01`. The policy forbids intermediate exits/relaunches and
extra response inputs; this final-cycle binding respects those restrictions.
The app-specific `close_app` action may need three Back inputs (Settings→Timer,
Timer→Statistics, Statistics→exit), and its receipt must prove the app stayed
owned before each input and reached idle.

## Live evidence

The retained evidence supports **PASS** for all eight required checks and both
optional capability checks. No unresolved observation, verdict, or cleanup
discrepancy was found within this run's scope.

- The durable job, ordinary test verdict, and required acceptance all say PASS.
  All **48 steps** completed OK and all **16 assertions** passed. The frozen
  specification matches the reviewed contract; required checks bind to the
  second launch rather than combining two app instances.
- All **177 attempt artifact entries** exist and match their recorded sizes and
  SHA-256 hashes. Every screenshot was independently checked against its raw
  1,024-byte framebuffer using the device's bit layout, and all asserted pixels
  were read directly from the PNGs. The reviewer also viewed the relaunch and
  changed screenshots: Focus visibly changes **26 min → 25 min**. Other
  settings remain Short Break 5 min, Long Break 30 min, and Buzz Mode Once.
- Full-frame comparisons independently confirm the restored and reloaded
  settings screens equal the saved-settings screen. Each settings read at
  `saved`, `after_discard`, `persisted`, and `after_required_discard` contains
  exactly **`1a 05 1e 01`**. Both the earlier discard and the final unsaved edit
  therefore preserve the saved 26-minute setting.
- Required intervals recomputed from monotonic step timestamps are
  **2,405.070 ms** readiness, **1,086.808 ms** response, and **2,663.403 ms** exit.
  Each is below its 5,000 ms bound. The response interval includes one bound
  Left press with no other input. Required liveness receipts name the owned
  `Pomodoro Verify` app and the selected FAP hash.
- The explicit close action records **three Back inputs**. Loader observations
  after the first two still name `Pomodoro Verify`; the third reaches idle.
  The final bound idle query independently reports no running application.
- The original device is UID `7B99520127E18000`, target 7, clean Official
  **1.5.1 / 9e810dc3**, API **88.2**, protobuf **0.25**. Final health and the
  separate final probe identify the same device and idle loader. The serial
  transport is released and there are no cleanup errors.
- Cleanup removes the checksum-matched settings file, removes and verifies
  absence of its empty test namespace `/ext/apps_data/hw_verify_pomodoro`, and
  downloads and hashes the owned FAP before uninstalling it with verified
  absence. The config's containing directory being absent also establishes
  that its file is absent. No cleanup success was used as a substitute for the
  explicit controlled-exit result.
- The selected FAP bytes match the checked-in 32,860-byte public-app build,
  SHA-256 `10f4bd38583def94efdd2e93458a8a219cf2d5dece90fa4ea9c3f5f109731e12`,
  MD5 `bbfbc9c1a0685e64e47138cbe223d2eb`. Both install and pre-uninstall receipts
  match. The reviewer verified all **42 upstream snapshot file hashes**.
- The installed 0.7.0 wheel has SHA-256
  `980a210e2bacfd5c4808de7a81c181e25a12cddc8e47500eb929e69d631132de`;
  all **18 packaged Python modules** match current source byte for byte.

Primary evidence: [attempt report](pomodoro-job/attempts/0001/report.json),
[job result](job-result.json), [final probe](final-probe-result.json), and
[package identity](package.json).

## Limits

This establishes one successful settings, persistence, responsiveness, and exit
cycle for the isolated public Pomodoro artifact on this device and pinned
firmware. It does not establish long-duration countdown accuracy, completion
notifications, endurance, all-input correctness, power-loss behavior, or
compatibility with other firmware. The build was reused with its pinned receipt;
no fresh compilation was required or inferred from this hardware run. The app's
settings and UI logic are exercised, while the documented isolation patch
suppresses global Dolphin deeds and changes identity/storage names.
