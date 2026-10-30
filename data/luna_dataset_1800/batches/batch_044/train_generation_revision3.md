# Batch 044 revision 3

Revision 3 preserves the five candidate IDs and every other row from revision 2. The restart candidate now observes two distinct one-shot callback records: it receives and verifies generation 1, calls the app-thread timer flush barrier before changing callback context, restarts the completed timer, flushes the restart command, and requires generation 2. This provides an observable restart contract without an elapsed-time assertion and without changing context while a callback may still be using it.

The allocation-check correction from revision 2 is retained: pinned `malloc` fails fast through `furi_check`, so allocation APIs do not return `NULL` for recovery branches. No status-returning error checks were removed.

Candidate JSONL SHA-256: `e2c08bb5e0a6fc9d107670f2dd38c39e78e306cad9e8c8de67c236ffe15ac508`. All five rows passed `RawCandidateSeed.model_validate`. Source paths and source hashes remain pinned to Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0. No SDK build or timer mock was run.

At revision preparation the selected export was `export_auto_5edf09e5634541a6`, manifest SHA-256 `1ad67e89dc19b9df4cba6f98c8deab58295ac3ac0c84d64e7e5eb91bb1475a40`; registry SHA-256 was `1029850de7f20c333deeb13486929fd2f8269981c8ccc6bc97617f8c3a08061f`. Reviewer should stage against current progress.
