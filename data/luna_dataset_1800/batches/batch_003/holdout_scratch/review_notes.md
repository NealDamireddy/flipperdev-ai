# Batch 003 source and transformation notes

Pinned API declarations were inspected in Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`:

- `furi/core/semaphore.h`: acquire `(FuriSemaphore*, uint32_t)`, release `(FuriSemaphore*)`, get_count `(FuriSemaphore*)`, get_space `(FuriSemaphore*)`.
- `furi/core/event_flag.h`: type is `FuriEventFlag`; set/clear each take instance and mask; wait takes instance, mask, options, timeout.
- `furi/core/base.h`: valid constants include `FuriFlagWaitAny`, `FuriFlagWaitAll`, `FuriFlagNoClear`, `FuriStatusErrorResource`, and `FuriFlagErrorResource`; there is no `FuriFlagWaitAllBits` or `FuriStatusErrorEmpty`.

Every initial broken app is copied from a parent’s accepted answer and gets one textual substitution. The parent `application.fam` remains identical. No timing, cleanup, runtime behavior, or unrelated source edits are introduced.
