# Verification summary

- Overall status **FAIL**
- Test verdict **FAIL**
- Assertions 0 pass, 1 fail, 0 error, 5 skipped
- Connection released

## Required acceptance

- Verdict **FAIL**
- device_readiness: **PASS** — Device profile, idle loader and target absence verified
- artifact_compatibility: **PASS** — FAP matches the pinned target/API profile
- installation_integrity: **PASS** — Installed bytes match the frozen artifact
- launch_readiness: **FAIL** — A required assertion did not pass
- responsiveness: **NOT_RUN** — Required evidence has not been collected
- controlled_exit: **NOT_RUN** — Required evidence has not been collected
- cleanup: **PASS** — Declared cleanup and app absence verified
- final_device_health: **PASS** — Same device responds idle after cleanup and lease is released

## Capability checks

- lifecycle: **FAIL** (interactive.lifecycle v1)
- Cleanup completed

## Evidence

- [Lifecycle receipt](report.json)
- [Specification snapshot](spec.json)
- [Install input](install.fap) SHA-256 `0002ef9689bb029cf1df716a442cdd6a127e3aba2f1faecde43692933696d888`
