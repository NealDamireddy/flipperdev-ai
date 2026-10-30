# Batch 023 novelty cards

Reviewed against selected export `export_auto_6653b63e47f089d3`, all accepted mutex/queue/GUI/service/peripheral rows, and the relevant pinned public headers and implementations.

| Planned candidate | Closest accepted examples | Behavioral difference |
|---|---|---|
| `b023_train_mq_01` | `b002_train_mq_02` (simple FIFO); `b006_train_mq_01` (drain three records and sum) | Exercise the queue's circular storage reuse: dequeue from a full three-slot queue, enqueue into the freed slot, then drain the remaining pre-wrap records followed by the post-wrap record. The oracle is the exact FIFO sequence across the wrapped write index, not a larger FIFO batch or capacity query. |
| `b023_train_i2c_01` | `b020_train_i2c_02` (reversible whole-byte mode write and restore); `b020_train_i2c_01` (read-only multi-byte sensor conversion) | Perform a masked read-modify-write of a reversible control register. Preserve all unowned bits, change only a task-defined field, validate readback, and compensate with the saved original byte on write/readback failure. The core behavior is field ownership and rollback across an RMW transaction, rather than assigning/restoring an entire byte. |

The family inventory was reviewed for additional candidates. Mutex owner/recursion cases, queue reset/transaction cases, the registered GUI workflows, ADC/RTC/power readings, and UART/SPI tasks are already dense or would be protocol/value variants. I am authoring these two distinct workflows only.
