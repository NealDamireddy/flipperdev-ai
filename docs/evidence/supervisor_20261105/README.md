# Autonomous supervisor acceptance — November 5, 2026

Version 0.8.0 adds packaged contract-author, independent contract-review, and
independent evidence-review roles around a durable supervisor. This campaign
exercised the installed wheel on the physical Flipper using real Codex CLI calls.
The implementation is committed at `f78f7ca9`; `package.json` identifies the exact
wheel and verifies all 21 Python modules against source.

## Results

| Campaign | Supervisor | Hardware acceptance | Runtime role calls |
| --- | --- | --- | --- |
| Normal | PASS | PASS, all 8 checks | 3 completed calls |
| SIGKILL followed by automatic resume | PASS | Fresh attempt PASS, all 8 checks | 3 completed calls total |

Each completed hardware attempt executed **49 steps and 16 passing assertions**
on the pinned isolated public Pomodoro build. Runtime authoring selected its own
required-check bindings from the immutable plan and source context; no acceptance
contract was prefilled. Separate fresh review calls approved the contract and
assessed the structured evidence. Both plans retained the original test actions,
expected values, app identity, and cleanup scope. Only the acceptance binding and
specification version were authored.

The test driver made public CLI calls only. Once started, it did not author or
edit model responses, approve contracts, operate USB, interpret results for the
supervisor, or perform recovery. No chat-driven stage-by-stage coordination took
place within either successful run. The driver automatically sent SIGKILL to its
own supervisor child at the journaled `supervisor_recovery_window` wait, then
invoked `supervisor-resume`. The device app was open and no serial transaction was
active at that chosen interruption point.

The interrupted campaign retained:

1. Attempt 1: **INTERRUPTED**, tests **NOT_RUN**, required acceptance **INCOMPLETE**.
2. Recovery 1: **CLEAN**, recorded separately from test acceptance.
3. Attempt 2: **PASS**, 49 steps, 16 assertions, all 8 required checks.

The author and contract-review calls were reused on resume. The evidence reviewer
was the only subsequent role call. The original interrupted attempt was never
relabeled PASS. The frozen approved specification was reused for recovery and
the new attempt. The OS releases process resources after SIGKILL; the interrupted
report correctly retains its last known claimed-connection state, while recovery
and the completed attempt establish later cleanup and release.

## Device and cleanup

Both completed attempts removed the checksum-matched app, saved settings file,
and empty test-data directory, with verified absence and no cleanup errors.
A separate final probe confirmed device UID `7B99520127E18000`, Official
1.5.1 / `9e810dc3`, API 88.2, idle loader, and released serial connection.
No firmware modification was needed in this campaign.

The artifact is the previously built MIT-licensed public Flipp Pomodoro fixture
pinned at upstream `f274d47cde1d376207d36039ff9111afc1c65330`, with isolated test
identity/storage and suppressed Dolphin deeds. This campaign did not rebuild it.
The FAP SHA-256 is `10f4bd38583def94efdd2e93458a8a219cf2d5dece90fa4ea9c3f5f109731e12`.

## Initial failure and correction

`campaign/` retains the first live attempt, against implementation `57463261`
and the wheel identified by `package-initial.json`. Its author returned both
before and after assertion indices for a response role that allows only after
indices. Validation rejected it **before USB use**. No response or expected value
was manually altered. The failed model output and error remain archived.

The implementation was corrected with explicit observation-index instructions
and one bounded author-validation feedback retry. A retry preserves expectations,
retains the rejected candidate/error, and consumes an additional call. It only
runs when capacity remains for both mandatory reviews. Provider failures,
reviewer rejection, and hardware assertion failures do not activate this retry.
Offline tests prove valid correction, repeated-invalid exhaustion, no budget
refund, and no USB access when mandatory review capacity is unavailable. The
successful final campaigns each needed just one author call, so the correction
retry path itself is covered offline rather than demonstrated by these final
hardware runs.

## Evidence and independent checks

- `campaign-final/commands.json`: exact external CLI commands, exit codes,
  SIGKILL PID and journal barrier receipt.
- `campaign-final/driver.json`: driver/objective hashes and completion.
- `campaign-final/{normal,interruption}/supervisor.json`: durable phase, consumed
  calls, approved-spec/report hashes and job binding.
- `model-*.context.json`, `model-*.response.json`, and `model-*/`: frozen role
  inputs/outputs and real Codex audit/events. Each role used a fresh ephemeral
  tool-disabled turn through the existing ChatGPT login, requested model
  `gpt-5.6-sol`; no API billing fallback was used.
- `job/`: frozen app/spec, checkpointed SQLite database, original attempts,
  recovery, raw serial/framebuffer evidence, screenshots and cleanup receipts.
- `final-probe/`: independent post-campaign device health capture.
- [REVIEW.md](REVIEW.md): separate development-agent audit of source and live
  evidence, including raw captures. This audit is additional to the runtime
  evidence-review role.

**448 offline tests passed**; full output is retained in `offline-tests.txt`.
The independent audit covers SIGKILL at four state-machine boundaries, rejected
contracts, invalid citations, tamper detection, model budgets and failed behavior.
Final hardware demonstrations cover only a declared idle-wire interruption, not
power loss or killing during an active upload. Runtime evidence review consumes
structured pixel/file observations and metadata; it does not itself view images.

## Reproduce

See [the supervisor guide](../../SUPERVISOR.md) for normal commands and the single
acceptance-driver command. Use a new evidence directory. Archived absolute paths
refer to this original checkout; relative artifact paths remain within each job.
The system still requires a trusted baseline with meaningful expected values.
It is not arbitrary goal-to-test generation or an OS process supervisor: after a
process kill, a caller/service must invoke resume, as the test driver did here.
