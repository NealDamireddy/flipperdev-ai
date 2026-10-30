# Batch 053 novelty cards

Compared against the current selected TEST export, including accepted Heatshrink parents B007, B009, B013, and B047.

| Candidate | New behavior | Nearest existing comparison |
|---|---|---|
| `b053_test_hs_stream_rewind_01` | Reset a partially consumed `CompressStreamDecoder`, reposition its external reader, replay the same prefix, and continue. | B013 tests chunked reading and forward seek; it does not reset the decoder or coordinate the caller-owned compressed source on rewind. |
| `b053_test_hs_stream_retry_atomic_01` | A short output sink fails the first streamed decode into private staging; the public result stays unchanged; a fresh source position retries successfully before commit. | B047 checks the short-sink failure return and accepted byte count. This adds transactional publication and decoder reuse after retry. |
| `b053_test_hs_icon_buffer_lifetime_01` | Decode two compressed icons through one `CompressIcon`; retain a copy of the first result across the next decode. | B007 tests an uncompressed icon pointer into the source. This exercises compressed scratch-buffer ownership and the documented next-decode lifetime boundary. |

All three rows use fixed source-backed behavior and were run against the pinned compression implementation and pinned Heatshrink/uzlib submodules. The expected payloads are generated independently of the decoder from fixed byte patterns; the app checks the decoded content byte-for-byte.
