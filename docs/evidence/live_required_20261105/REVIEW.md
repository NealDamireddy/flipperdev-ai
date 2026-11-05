# Independent hardware acceptance evidence review

Reviewed 2026-11-05 by a separate agent. The reviewer did not operate USB, update
firmware, run either hardware case, change implementation/specifications, or
invoke a model backend. This review examined the retained evidence and current
source independently of the session that operated the device.

## Result

The retained evidence supports both intended outcomes: the positive case received
**PASS** and the deliberately incorrect negative case received **FAIL**. No
unresolved evidence or verdict discrepancy was found within this review scope.

| Required check | Positive | Negative |
| --- | --- | --- |
| Device readiness | PASS | PASS |
| Artifact compatibility | PASS | PASS |
| Installation integrity | PASS | PASS |
| Launch readiness | PASS | FAIL |
| Responsiveness | PASS | NOT_RUN |
| Controlled exit | PASS | NOT_RUN |
| Cleanup | PASS | PASS |
| Final device health | PASS | PASS |

Durable job, ordinary test, and acceptance verdicts agree for each case. The
negative run stopped after the initial failed pixel assertion; later steps and
assertions were skipped. Its cleanup success did not upgrade its acceptance.

## Independently checked evidence

- Both staged specifications preserve the checked-in required Counter cases,
  behavior contracts, cleanup declarations, and optional capabilities exactly.
  Only the app input was changed from a source project to a frozen FAP.
- The FAP is 3,096 bytes with SHA-256
  `0002ef9689bb029cf1df716a442cdd6a127e3aba2f1faecde43692933696d888`
  and MD5 `c3ee5b5581ff26b396b042098d3bee5a`. Both installation receipts match
  these hashes, the owned remote path, and application name. The uninstall
  evidence downloaded the same FAP before deletion.
- The v0.7.0 wheel SHA-256 is
  `980a210e2bacfd5c4808de7a81c181e25a12cddc8e47500eb929e69d631132de`.
  The reviewer recomputed this hash and compared every one of the 18 packaged
  Python source modules byte for byte with the checkout; all match.
- All **86** positive and **43** negative attempt artifact entries exist and
  match their recorded SHA-256 hashes. PNG contents were loaded independently
  rather than relying only on assertion labels.
- Both attempts and final health identify UID `7B99520127E18000`, hardware target
  7, clean Official firmware **1.5.1**, commit `9e810dc3`, API **88.2**, and
  protobuf **0.25**. The short commit matches the harness's full pinned commit.
  The archived official firmware manifest declares the same version/commit/target.
  The qFlipper update log finishes with Full Update SUCCESS; the backup log
  finishes with Backup Internal storage SUCCESS. The private backup contents
  were not part of this evidence audit.
- The positive run completes all **18** operations and all **six** assertions.
  The initial PNG has white `(9,40)` and black `(4,35)`. After OK, `(9,40)` is
  black and `(24,40)` remains white. The complete RGB frame after Up equals
  the one-count frame. The complete frame after relaunch equals the zero-count
  frame. Both explicit idle queries report no running application.
- Positive contract intervals recomputed from monotonic timestamps are about
  **731 ms** for readiness, **512 ms** for response, and **708 ms** for exit;
  each is below its 5,000 ms bound. Liveness receipts at the required boundaries
  identify the same owned app name and FAP hash.
- The negative initial PNG has black `(4,35)` while its deliberately incorrect
  baseline requires white. Its other initial pixel is correct. This is a real
  observation mismatch, rather than an installation, timeout, or connection error.
- Both runs uninstall `/ext/apps/Tools/hw_verify_required_counter.fap` with
  `verified_absent: true`, have no cleanup errors, finish with idle loader on
  the original device, and record a released transport. The negative cleanup
  first closes the owned running app with Back; it does not claim that this
  cleanup action satisfied the skipped controlled-exit contract.
- The separate final probe also returns OK, idle loader, and released transport.

Primary receipts: [positive report](positive-job/attempts/0001/report.json),
[negative report](negative-job/attempts/0001/report.json),
[final probe](final-probe-result.json), and [package record](package.json).

## Limits

This establishes one positive and one deliberate-negative acceptance cycle for
the pinned Counter artifact on this device and firmware. It does not establish
all-input correctness, long-duration stability, power-loss recovery, or behavior
of arbitrary public applications. The selected pixels are intentionally simple
application oracles. No broader claim was inferred from their passing result.
