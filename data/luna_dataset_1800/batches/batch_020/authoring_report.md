# Batch 020 authoring notes

Six TRAIN candidates were authored with native GPT-6-Luna medium session `01a18a9f-798a-7460-b472-11947d2ade5a`, using only the three newly registered batch-020 TRAIN families. Every row contains a complete `application.fam` and `main.c`, pinned source paths, manifest blob/SHA metadata, GPL-3.0 license, and an explicit hardware protocol precondition. These are candidate rows, not accepted examples; no SDK build or hardware run was performed.

| Candidate | Novel behavior and fixture | Ownership and failure handling |
| --- | --- | --- |
| `b020_train_i2c_01` | Reads a 3-byte register block from a task-specified 7-bit sensor fixture, then converts signed Q8.8 bytes and reports a separate status byte. | External handle only; 100 ms read; release precedes decode; failed/partial transfer returns without touching data. Fixture explicitly allows the HAL's STOP-separated pointer-write/read. |
| `b020_train_i2c_02` | Stages a full-byte reversible sensor-mode update and verifies readback; on unverified write, restores and verifies the saved mode. | External handle acquired once and released through one cleanup label; every boolean gates output use; no fixed live prior mode is asserted. |
| `b020_train_spi_01` | One fixed 4-byte full-duplex sample frame with a protocol status bit gating signed sample decode. | Initializes/deinitializes the PA4 external handle; acquire/release contains the whole CS transaction; failure/not-ready paths never decode sample bytes. Timeout is not claimed as stuck-transfer recovery. |
| `b020_train_spi_02` | Sends a 2-byte register command then clocks a 2-byte response under the same PC3 CS assertion. | External-extra handle lifecycle is symmetric; zero-initialized RX buffer supplies fixture-required zero dummy bytes; TX failure prevents RX, RX failure prevents decode. |
| `b020_train_uart_01` | Builds a binary command frame from a predeclared node and sample-count payload, computes XOR over exactly the six prefix bytes, and transmits seven bytes. | NULL lease is busy; unsupported baud releases the lease; 8N1 is explicit; TX completion precedes control release. No RX or peer-effect claim. |
| `b020_train_uart_02` | Validates period/count fields and formats a bounded ASCII configuration line, transmitting the exact non-NUL bytes. | Range and `snprintf` capacity errors occur before lease acquisition; NULL and unsupported-baud paths are distinct; TX completion precedes release. No RX or peer-acceptance claim. |

## API and source preflight

- I2C address arguments are right-justified 7-bit values in these tasks. The pinned transaction implementation passes them with `LL_I2C_ADDRSLAVE_7BIT` and does not require caller-side left shift.
- The I2C `read_mem` and `read_reg_8` paths use a STOP after the register-pointer TX and a new START for RX. The first fixture states that requirement. `read_reg_16` was avoided because the pinned implementation assigns its output before returning the transfer result.
- External SPI handle callbacks own CS transitions. Each SPI row uses one selected handle, short fixed frames, and balanced handle init/deinit plus acquire/release. Source inspection confirms its transfer-end helper marks `timeout` unused; no timeout-recovery guarantee is claimed.
- UART rows use only serial-control lease, supported-baud query, init/framing, TX, TX-wait, and control release. The release deinitializes the leased serial handle. Neither row uses RX callbacks or ISR code.
- Each source path and its `git_blob_sha`, SHA-256, commit, and license matches `data/corpus/manifest.jsonl` and pin `d3f89dfe2ef6b01839201598e9be1590cba80322`.
