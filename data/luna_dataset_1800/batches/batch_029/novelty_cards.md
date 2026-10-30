# Batch 029 novelty cards

Compared with the latest selected export `export_auto_80f0cb6fb7700dd4`, accepted I2C tasks, and the authored batch 023/027 workflows.

| Planned candidate | Closest accepted example | New API boundary behavior |
|---|---|---|
| `b029_train_i2c_01` | `b020_train_i2c_01` (pointer write ends with STOP, then device accepts a fresh START for read); `b027_train_i2c_01` (multi-register shadow commit) | Read a register block from a fixture that requires a repeated START. Use `furi_hal_i2c_tx_ext` with `BeginStart` / `EndAwaitRestart`, then only on success call `furi_hal_i2c_rx_ext` with `BeginRestart` / `EndStop`. This exercises the API's explicit transaction-continuation contract and failure boundary, rather than another STOP-separated read or a value variation. |

This is the only remaining peripheral contract I found that is both clearly distinct and within the registered public external-I2C family. No GUI/service/mutex/queue variant was added.
