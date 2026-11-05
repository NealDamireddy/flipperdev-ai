# Verification summary

- Overall status **ERROR**
- Test verdict **NOT_RUN**
- Assertions 0 pass, 0 fail, 0 error, 6 skipped
- Connection released

## Required acceptance

- Verdict **ERROR**
- device_readiness: **ERROR** — Device readiness evidence is incomplete or invalid
- artifact_compatibility: **PASS** — FAP matches the pinned target/API profile
- installation_integrity: **NOT_RUN** — Required evidence has not been collected
- launch_readiness: **NOT_RUN** — Required evidence has not been collected
- responsiveness: **NOT_RUN** — Required evidence has not been collected
- controlled_exit: **NOT_RUN** — Required evidence has not been collected
- cleanup: **NOT_RUN** — Required evidence has not been collected
- final_device_health: **NOT_RUN** — Required evidence has not been collected

## Capability checks

- lifecycle: **NOT_RUN** (interactive.lifecycle v1)
- increment_response: **NOT_RUN** (interactive.response v1)
- Cleanup was not required

## Verification error

{"code": "firmware_mismatch", "message": "Write actions require pinned Official 1.5.1 firmware", "details": {"identity": {"format.major": "3", "format.minor": "3", "hardware.model": "Flipper Zero", "hardware.uid": "7B99520127E18000", "hardware.otp.ver": "2", "hardware.timestamp": "1698116983", "hardware.ver": "12", "hardware.target": "7", "hardware.body": "9", "hardware.connect": "6", "hardware.display": "1", "hardware.color": "2", "hardware.region.builtin": "4", "hardware.region.provisioned": "US", "hardware.name": "Risamipl", "firmware.commit.hash": "3c1fa458", "firmware.commit.dirty": "false", "firmware.branch.name": "1.5.1-rc", "firmware.branch.num": "0", "firmware.version": "1.5.1-rc", "firmware.build.date": "05-10-2026", "firmware.target": "7", "firmware.api.major": "88", "firmware.api.minor": "2", "firmware.origin.fork": "Official", "firmware.origin.git": "https://github.com/flipperdevices/flipperzero-firmware", "radio.alive": "true", "radio.mode": "Stack", "radio.fus.major": "1", "radio.fus.minor": "2", "radio.fus.sub": "0", "radio.fus.sram2b": "16K", "radio.fus.sram2a": "0K", "radio.fus.flash": "24K", "radio.stack.type": "3", "radio.stack.major": "1", "radio.stack.minor": "20", "radio.stack.sub": "0", "radio.stack.branch": "0", "radio.stack.release": "2", "radio.stack.sram2b": "19K", "radio.stack.sram2a": "14K", "radio.stack.sram1": "0K", "radio.stack.flash": "116K", "radio.ble.mac": "7B995227E180", "enclave.keys.valid": "10", "enclave.valid": "true", "system.debug": "0", "system.lock": "0", "system.orient": "0", "system.sleep.legacy": "0", "system.stealth": "0", "system.heap.track": "0", "system.boot": "0", "system.locale.time": "0", "system.locale.date": "0", "system.locale.unit": "0", "system.log.level": "0", "protobuf.version.major": "0", "protobuf.version.minor": "25"}, "expected_commit": "9e810dc399e027e48ce07751df72168abbb19065"}}

## Evidence

- [Lifecycle receipt](report.json)
- [Specification snapshot](spec.json)
- [Install input](install.fap) SHA-256 `0002ef9689bb029cf1df716a442cdd6a127e3aba2f1faecde43692933696d888`
