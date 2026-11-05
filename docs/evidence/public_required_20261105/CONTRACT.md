# Public Flipp Pomodoro behavior contract

Defined from pinned public source and the existing checked-in Pomodoro baseline
before this required-check hardware run. No expectations were derived by tuning
against this run's observations.

## Source and artifact

The upstream app is [Th3Un1q3/flipp_pomodoro at
`f274d47cde1d376207d36039ff9111afc1c65330`](https://github.com/Th3Un1q3/flipp_pomodoro/tree/f274d47cde1d376207d36039ff9111afc1c65330),
under the MIT license retained in
`hardware/experiments/flipp_pomodoro/upstream/LICENSE.md`. The vendored snapshot
and `upstream.sha256` preserve its provenance. The existing
`isolation.diff` changes the app ID/title and icon includes, isolates settings
under `/ext/apps_data/hw_verify_pomodoro`, and suppresses global Dolphin deeds.
It retains the settings and scene behavior exercised here. This is a public
app with documented local isolation changes, rather than an unmodified store
binary. No new app changes or rebuild were needed for this contract.

The selected existing source-built artifact is
`hardware/experiments/flipp_pomodoro/builds/official_1_5_1_final/hw_verify_pomodoro.fap`,
SHA-256 `10f4bd38583def94efdd2e93458a8a219cf2d5dece90fa4ea9c3f5f109731e12`.
Its existing `build.json` and `sources.json` record the pinned Official 1.5.1 SDK,
compiler, sources and output. The required policy additionally checks target 7 /
API 88.2 before installation.

## Expected behavior and oracles

The settings module defines defaults 25, 5, 30 minutes with notification mode
Once (`01`). The configuration view starts on Focus and increments/decrements
it by one on Right/Left input. Its Save callback writes the four-byte settings
struct and returns to Timer. Config Back returns without saving. Therefore
saving Focus 26 produces bytes `1a 05 1e 01`; a discarded edit must leave those
bytes unchanged and a later launch must reload them.

The spec retains all fourteen assertions from `pomodoro.verify.json`, including
pre-existing pixel expectations for the selected settings row and 25/26 minute
glyphs, exact saved-file bytes, and full-screen equality after discard/relaunch.
It adds the inverse response (26 to 25) using those same existing 25-minute pixel
expectations, then checks that closing without Save preserves the 26-minute
file. These are sampled pixel oracles, strengthened by file and full-frame
checks; they do not implement general OCR.

## Required roles

| Role | Bound operations | Expected evidence |
| --- | --- | --- |
| Readiness | `relaunch` → `reloaded` | Existing assertion 13: settings screen shows saved 26-minute Focus. |
| Responsiveness | `reloaded` → `required_decrease_focus` → `required_changed` | New assertion 14: one Left input changes selected Focus from 26 to 25; overlapping glyph pixels change. |
| Controlled exit | `required_exit` → `final_idle` | Existing assertion 7: loader is exactly idle after owned `close_app`. |

Each role has a 5000 ms deadline. The bound lifecycle is the second launch,
which follows the first cycle's explicit exit and idle observation. No Back or
relaunch occurs inside that required instance before its exit action. The
response interval contains only one mutating input, settling, and the existing
read-only persisted-file observation.

Required close occurs from Settings. The source's scene transitions require
three Back inputs: Settings → Timer → Statistics → exit. The existing shared
cleanup budget remains three; earlier steps use explicit case inputs and do not
consume that cleanup budget. Thus early failures retain the complete fallback
budget, while the final owned close ends idle. The post-close assertion 15
checks `1a051e01` again to prove that the final unsaved edit was discarded.

The existing optional lifecycle and settings-persistence capabilities retain
their original bindings; they supplement the mandatory eight checks.

## Scope, cleanup, and frozen input

The spec has 48 steps and 16 assertions. It exercises save, unsaved discard,
restart persistence, real input-dependent display change, owned exit, and all
eight framework requirements. It does not claim timer completion, notification
quality, statistics accuracy, malformed configuration handling, exhaustive UI
behavior, memory-leak freedom, or compatibility with other firmware.

The app destination and isolated data root must be absent at setup. Teardown
removes the checksum-matched app, exact test-owned config file, and empty data
directory, then verifies device health and releases the transport. User's normal
Pomodoro namespace is outside the contract.

Frozen specification SHA-256: `a8ec2aa42957bd1a10f785ceb6b8e357df124d29f247c30a04b926163c05cc28`.
Offline command: `hardware/.venv/bin/flipper-hw validate hardware/cases/pomodoro.required.verify.json`.
Result before hardware execution: **OK**, 48 steps, 16 assertions; acceptance
correctly remains **INCOMPLETE** until receipts are collected.
