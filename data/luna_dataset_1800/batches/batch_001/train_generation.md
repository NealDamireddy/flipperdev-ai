# Batch 001 train candidate generation

Generated 30 new native Luna-authored training candidates across five families. The SimpleArray family is short by six candidates. Its opaque allocation and initialization behavior was not sufficiently verified to support safe, independently asserted examples, so I omitted that family rather than assume allocator initialization semantics. No Qwen or model API calls were used. Each candidate has a complete `application.fam` plus one C program with an external `int32_t entry(void*)`, assertions, and teardown for allocated resources.

## Scenarios

| Family | Candidate scenarios |
|---|---|
| `v2_furi_string_builder` | formatted allocation; bounded string assignment; case-insensitive suffix; search from offset; replace all; swap values |
| `train_family_furi_mutex_synchronization` | recursive nesting; nonrecursive immediate contention; owner transitions across recursive releases; zero-timeout contention/reacquisition; finite timeout success; paired normal/recursive contention comparison |
| `scale_hex_conversion` | mixed-case pair parsing; invalid pair output preservation; byte-array parse; 64-bit parse byte order; uppercase byte formatting; zero-length formatting |
| `scale_crc32_calculation` | standard CRC-32 check vector; empty update; chained chunks; binary zero/high-bit bytes; seed dependence; one-byte final chunk |
| `scale_varint_encoding` | 127/128 boundary; `UINT32_MAX`; signed values in both directions; zero representation; documented lower signed endpoint; stop at first terminator |
| `scale_simple_array` | 0 candidates; pinned implementation’s opaque instance state is uninitialized, making normal init/copy calls unsafe to assert as valid behaviors |

## Provenance and API grounding

All source paths are restricted to each family’s pinned header and implementation listed in `family_registry.json`. Provenance uses the registry’s Momentum Firmware pin `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0, and the matching `data/corpus/manifest.jsonl` blob SHA and content SHA-256 for each path. The candidate code was newly authored from API declarations and implementation behavior, not copied from source. Exported calls were cross-checked against `Momentum-Firmware/targets/f7/api_symbols.csv`; prior v1/v2 exports were inspected to avoid duplicating their string-builder and mutex examples. No held-out validation/test family source or API was used. The SimpleArray shortfall reflects unresolved allocator initialization behavior in the opaque API; no upstream defect is claimed.

Author task: `/root/luna_production_train`. Generator session ID: `01a1894c-a0f5-72f0-a65a-ce26afdba55a` (`CODEX_THREAD_ID`).

The records are generation candidates only. They have not been compiled or independently reviewed; no acceptance or runtime/device behavior is claimed.
