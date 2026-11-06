# Independent capability framework review

Date: 2026-11-05. Scope: offline implementation review of interactive/v1 and
interactive.saved_settings.explicit_save/v1 on the shared implementation branch.
The reviewer owned only this report and tests/test_capability_independent.py.
Implementation owners corrected findings; the reviewer reran regressions.
No USB, serial session, live model, application upload, or firmware change was
performed by this reviewer. Hardware acceptance remains blocked by the known
Official 1.5.1-rc versus admitted Official 1.5.1 firmware mismatch.

## Findings corrected during review

1. A matching screenshot arriving after the observation deadline initially
   passed. A controlled-clock regression reproduced this. Late acquisitions now
   raise observation_deadline, retain evidence, and cannot PASS. Transport calls
   are not interruptible by the observation loop; deadlines reject late results
   rather than promising cancellation at an exact wall-clock instant.
2. The initial combined commit/reopen route could consist of a wait and falsely
   satisfy the procedure. The contract now requires input-bearing routes and
   separate commit, leave, and reopen phases with a distinguishable outside state.
   Discard was likewise split into edit, leave, and reopen phases.
3. Python boolean/integer equality allowed True as a selected integer value.
   Contract validation now requires exact selected-value types.
4. The contract was strengthened with state descriptions, requirement statements,
   an explicit static-pixel transition declaration, and explicit discard support.
   Unknown expectations and source-only candidates block acceptance.

## Verification evidence

Reviewer command from repository root:

```
hardware/.venv/bin/python -m pytest hardware/tests/test_capability_independent.py hardware/tests/test_capability_execution.py hardware/tests/test_capability_contract.py hardware/tests/test_capability_compile.py hardware/tests/test_capabilities.py hardware/tests/test_controller.py hardware/tests/test_jobs.py hardware/tests/test_device.py -q
```

Result: **91 passed in 3.99s**. The independent file contributes 24 tests.
All device test doubles remain offline. These results are software verification,
not fresh physical acceptance of Counter, Pomodoro, or any public application.

Independent adversarial coverage includes:

- A valid contradictory screenshot yields FAIL and stops subsequent input;
  navigation mismatch raises a precondition error rather than an application FAIL.
- Ownership loss during acquisition, changed image artifacts, and late frames
  cannot pass. Advisory metadata is not trusted instead of image pixels.
- Aggregate observation sample limits reject a case exceeding 120 samples.
- Required profile requirements cannot disappear; source candidates and unresolved
  expectations block; A/B aliases cannot reuse the same pixel oracle.
- Unknown discard support, wait-only commit routes, and wrong value types reject.
- Removing a required compiled check, step, assertion, or changing the embedded
  accepted contract causes exact recompile validation to reject the plan.
- Missing or duplicate receipts prevent complete acceptance; cleanup errors prevent
  whole-job acceptance even when individual behavior checks pass.
- Frozen controller contract changes reject before a model or device call;
  navigation responses cannot supply new expected states.
- An agent ambiguity is durably BLOCKED_EXPECTATION, creates no job, and does not
  resume automatically into hardware execution.

An independent mismatched-firmware test confirms that v2 verification calls only
claim, probe, and release: no command, installation, or cleanup mutation occurs.
The receipt records firmware_mismatch and a NOT_RUN test verdict. Code inspection
confirms the existing pinned validator runs before installation intent. The controller
freezes the built artifact and contract, accepts only missing route actions, and
binds the accepted compiled proposal to the durable job. Existing bounded model
calls, attempts, and recoveries remain the retry limits; per-case observation and
input limits reset for an explicitly authorized new attempt.

## Acceptance and deliberate limits

The reviewed offline implementation is suitable as the first rigid capability
framework increment. No unresolved defect was found in the tested paths. A full
suite and installed-wheel check are lead acceptance responsibilities and are not
claimed by the command above.

Pixel predicates and static-region declarations are trusted, approved contract
inputs. Neither a count of anchor pixels nor a changed pixel independently proves
semantic correctness or input causality. A wrongly authored expectation remains a
wrong expectation; the framework prevents the navigation agent from rewriting it.

The saved-settings profile covers one selected setting/value pair, with separate
commit/reopen and restart observations. It does not certify every setting, all
values, autosave, save-on-exit, malformed storage, or all behavioral effects.
File equality does not substitute for visible restart restoration. Applied-effect
coverage is required when explicitly declared in the accepted contract; the
framework cannot prove that arbitrary objective prose was exhaustively translated
into that declaration.

Executable reviewer diagnostics are deferred. Analysis remains advisory and does
not authorize new inputs or change prior verdicts. More sophisticated semantic
oracles, causal controls for animated states, diagnostics, and physical acceptance
on admitted firmware require later work.

## Installed distribution and final CLI follow-up

Reviewed the lead's `capability_framework/installed_package.json` receipt. It
records five successful CLI commands from the installed 0.7.0 wheel outside the
checkout: contract validation, compilation, compiled-spec validation, controller
creation, and controller status. The smoke uses the packaged test FAP; it does not
build or execute the public Counter application. The controller remains READY
with no job and no model calls. The receipt declares zero device connections.

The reviewer independently matched the wheel and sdist SHA-256 values against
`/tmp/flipper-capability-dist`, confirmed Python imported flipper_hardware from
`/tmp/flipper-capability-installed/lib/python3.12/site-packages`, and invoked the
installed `capabilities` command. It correctly separates legacy optional coverage
from the two required profiles.

Reviewed the CLI output-parent normalization fix: compilation computes relative
artifact paths and validates using the same resolved parent directory, including
macOS `/var` aliases. Exclusive creation still prevents overwriting an existing
compiled output. Reran the controller and independent review files: **29 passed in
0.24s**. No defect found in these final additions. Full-suite acceptance remains
the lead's separately recorded check.

The final reasoning-process cleanup adjustment was also reviewed. PermissionError
from process-group termination is suppressed only after poll confirms that the
child exited; a live-child permission failure still propagates. Both branches
have regressions. Controller plus reasoning tests passed: **29 passed in 3.29s**.
This check uses fake subprocess fixtures, not live model calls.

Final lead acceptance reports **389 passed in 14.61s**. After the cleanup fix,
the lead rebuilt and reinstalled 0.7.0 and repeated the five offline CLI checks.
The reviewer rechecked the final distribution hashes against the updated
installed_package.json; both wheel and sdist match. Review complete: accepted
for the documented offline scope; physical acceptance remains blocked.
