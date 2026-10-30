# Batch 068 novelty cards

## b068_test_heatshrink_framed_size_gate_01
- Closest selected examples: `b013_test_heatshrink_01` streams chunks and checks tell positions; `b053_test_hs_stream_retry_atomic_01` stages callback output after an I/O failure.
- New behavior: wraps raw Heatshrink data in a bounded length-prefixed record and rejects both a decoded-length mismatch and an over-cap declaration before publishing.
- Distinction: validates application framing metadata against actual decoded size and output capacity; it does not use decoder seek, pointer lifetimes, or callback short-write behavior.

## b068_test_heatshrink_buffered_capacity_gate_01
- Closest selected example: `b009_test_diag_01` performs buffered encode/decode with a generously sized output.
- New behavior: verifies the buffered `compress_decode` output buffer succeeds at exact decoded size and fails one byte below that boundary, with caller-side publication kept transactional.
- Distinction: exercises the buffered decoder capacity contract, not a streamed sink boundary or length-prefixed stream.

## Deferred Format idea
A 64-bit required/optional capability negotiation draft was dropped from the handoff because actual host execution exposed a pinned FlipperFormat writer ABI mismatch on LP64: `%08lX` receives `uint32_t` arguments, which is valid on the 32-bit target but not this 64-bit host. No formatting shim or source substitution was introduced. Draft and failed host evidence remain under `test_scratch/` for future platform-aware review.
