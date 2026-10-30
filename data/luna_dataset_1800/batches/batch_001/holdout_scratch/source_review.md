# Authoring scratch: pinned API notes

Firmware tree inspected: `Momentum-Firmware`, HEAD `d3f89dfe2ef6b01839201598e9be1590cba80322`.

- Semaphore alloc validates `max_count > 0` and `initial_count <= max_count`; for max=1 it creates a binary semaphore, otherwise a counting semaphore.
- Zero-tick acquire is nonblocking. Empty acquire returns `FuriStatusErrorResource`, and failed takes do not notify or consume a token. Release at max capacity returns `FuriStatusErrorResource`.
- `furi_semaphore_get_count` reports occupied count; `furi_semaphore_get_space` reports available capacity.
- Event flag valid bits are 0 through 23. Wait rejects ISR mode. With zero timeout, missing wait-any or wait-all conditions return `FuriFlagErrorResource`.
- Event wait defaults to clearing requested bits upon success; `FuriFlagNoClear` suppresses that clear. Both wait and clear return the pre-clear bit snapshot per implementation comments and RTOS calls.
- Set returns the resulting bitset in task mode; successive disjoint sets accumulate.

No firmware files were modified. Source hash values in each row are copied from frozen seed records.
