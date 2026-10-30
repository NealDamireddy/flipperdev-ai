# Batch 009 holdout notes

- Compared the batch006 and batch007 holdout candidate scenarios before authoring; batch007 remains review-pending and was treated as unconfirmed evidence, so the implementation was checked directly.
- PubSub callbacks only copy the message into local staging state. Lookup, comparison, and application decisions occur after synchronous publication returns because callbacks execute while the implementation holds its mutex.
- ValueIndex integer lookups use exact equality and return the first match; zero is ambiguous between miss and index-zero. Float lookup uses one percent of each candidate. `float_is_equal` uses `FLT_EPSILON * max(abs(a), abs(b))`.
- The packet scenario uses BitBuffer LSB-first bit appends and resets before returning the semaphore lease. It is a fragmented packet assembly task, unlike batch006’s byte-payload frame leases.
- Color conversion outputs were calculated from pinned integer operations: hue 129 HSV maps to RGB {0,199,200}; RGB {40,200,100} maps to HSV {101,204,200}; RGB {200,40,100} maps to HSV {240,204,200}.
- Heatshrink APIs use a four-byte buffered header, while `compress_decode_streamed` consumes the raw codec stream. Gzip and fallback decoding are not used. Repeated identity data ensures the streamed example uses the compressed branch.
- Version metadata is read from the current Version handle; build-specific strings are not hard-coded, and unexported custom-name accessors are excluded.
- `author.py` builds source provenance from the frozen registry and proposal or existing accepted-family seeds. No registry entries or prior batch files were changed.
