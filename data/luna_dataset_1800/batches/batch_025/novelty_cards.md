# Batch 025 novelty cards

Compared with the latest selected train export, batch 023 work, and prior accepted candidates in the same source families.

| Planned candidate | Closest accepted rows | New behavior/state machine |
|---|---|---|
| `b025_train_mq_01` | `b006_train_mq_01` (FIFO drain/monotonic sequence/sum); `b005_train_mq_01` (typed event and command processing); `b023_train_mq_01` (FIFO across reused storage slot) | Reassemble a four-event stream with exactly one bounded future-event slot: retain sequence 2 when it arrives before 1, emit 1 then the retained 2, accept 3, and ignore a duplicate old 2. The result checks contiguous output and accumulation, rather than queue FIFO order, queue capacity, or transactional rollback. |
| `b025_train_spi_01` | `b020_train_spi_01` (status + signed sample decode); `b020_train_spi_02` (continuous-CS two-phase counter read) | Read a single fixed six-byte full-duplex external SPI record, validate CRC-16/CCITT-FALSE over the response fields, and decode version/signed offset only after checksum success. This adds a source-backed integrity gate and malformed-record path instead of another direct field decode. |

Other reviewed candidates were omitted: existing mutex ownership/recursion scenarios and GUI/service families are already dense; UART's approved initial scope is TX-only and protocol substitutions would be repetitive. These two tasks add state and data-integrity behavior with fixed, bounded app lifecycles.
