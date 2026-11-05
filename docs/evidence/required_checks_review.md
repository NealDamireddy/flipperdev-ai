# Independent required-check acceptance review

Reviewed on 2026-11-05. Scope: version-2 `interactive_app_v1`, its execution receipts, durable jobs, controller propagation, and coexistence with optional capability declarations. Review was performed independently of the implementation workers. No physical-device operation, model invocation, or network request was performed by this reviewer.

## Evidence

`hardware/tests/test_policy_independent.py` uses a separate simulated device, real PNG assertions, the checked-in FAP fixture, and independent ELF section parsing for metadata mutations. It exercises the real verifier, job engine, and controller. Its provider is a deterministic fake.

Checks cover:

- Complete lifecycle, input-dependent pixel change, explicit exit, cleanup, final identity, and transport release.
- Rejection before device claim of absent launch, diagnostic-only readiness, empty response assertions, unchanged pixel expectations, unsupported policy, and boolean deadlines.
- Input acknowledgements without behavior, app exit after response, elapsed response deadlines, changed final device identity, uninstall errors, and release errors cannot produce acceptance PASS.
- FAP API-major and hardware-target incompatibility is rejected before device claim.
- Legacy diagnostic PASS remains acceptance NOT_REQUESTED; optional capability declarations cannot replace the required policy in either specification version.
- Durable job summaries retain failed acceptance even when ordinary assertions pass. Cleanup recovery cannot upgrade interrupted acceptance to PASS.
- Controller preserves the frozen contract, passes acceptance evidence to analysis, rejects proposals attempting to replace the contract, and cannot turn false model claims into acceptance PASS.

## Findings corrected and rechecked

A case could insert `close_app` and a second launch after its declared response but before its declared exit. The initial implementation accepted this as PASS, combining behavior from one app instance with exit from another. The independent regression `test_required_lifecycle_cannot_switch_app_instance` reproduces this. The policy now rejects explicit exit/relaunch steps throughout the bound lifecycle, and the regression passes. Additional relaunch tests can follow the bound controlled exit.

A second end-to-end regression made the bound OK input do nothing while a later Right input changed the observed pixel. This initially received PASS. The policy now rejects other presses between the bound before/after observations. Independent checks also reject harness fixture writes/removals within the required lifecycle, preventing direct file substitution from qualifying as application response.

Final reviewer execution: **28 independent tests passed**. Combined policy, integration, and independent checks: **61 passed**. FAP incompatibility checks explicitly produce a FAIL or ERROR check entry before device claim. The reused-screenshot regression confirms that returning a previous screenshot receipt without a fresh capture is rejected. No unresolved correctness blocker was found within this review scope.

## Guarantees and limits

The policy qualifies specific declared observations, input changes, exit behavior, timing, installation, cleanup, and final health. Assertion results and acceptance remain separate. Version-1 specifications intentionally remain compatible and do not claim required acceptance.

This is not exhaustive application validation or proof against every crash. Screenshot sampling cannot establish causality for an asynchronous animation, loader identity cannot prove process continuity between samples, and a chosen pixel can be a weak application oracle. An agent or reviewer still needs to select meaningful expectations. File reads must produce fresh evidence artifacts, but choosing an app-specific file and interpreting its semantics remains a contract-authoring responsibility.

The acceptance profile is conservative and pinned to target 7 / API 88.2 / the supported firmware profile. These offline tests establish deterministic engine behavior, not real hardware timing, USB recovery reliability, power-loss resilience, or successful operation of every public application. Existing optional capability declarations describe selected extra coverage; their names do not confer acceptance.

## Installed-package hardware rejection evidence

The host subsequently ran the installed 0.7.0 wheel against the connected device. Independently inspected the saved [hardware report](required_checks_20261105/report.json), [durable job result](required_checks_20261105/job-result.json), and the retained raw transmit capture. Overall status and acceptance are ERROR, device_readiness is ERROR, and test_verdict is NOT_RUN. Installation and behavioral checks remain NOT_RUN; the connection was released without cleanup errors.

The device identifies itself as Official **1.5.1-rc**, commit **3c1fa458**, while the harness requires pinned Official **1.5.1**, commit **9e810dc399e027e48ce07751df72168abbb19065**. The recorded transmitted bytes contain only `help`, `info device`, `free`, and `loader info`. No installation, launch, input, deletion, or firmware change was attempted. This validates actual-device rejection and durable reporting for the incompatible firmware profile; it does **not** establish a successful live acceptance cycle on the currently connected firmware.

Compared the wheel `/tmp/flipper-required-dist-20261105/flipper_hardware_harness-0.7.0-py3-none-any.whl` directly with the current source. The policy, verification, runner, device, jobs, controller, CLI, and capabilities modules all match byte for byte. The reviewer performed no additional device access.
