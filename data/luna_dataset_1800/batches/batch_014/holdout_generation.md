# Batch 014 holdout authoring report

Authored 11 candidates for the registered test family `scale_flipper_format_memory_records`. The cases cover header and following-record roundtrip, string readback, strict versus default key search, comment/blank-line scanning, sequential duplicate-key reads, first-duplicate update semantics, bool and float typed-array counts/readback, append positioning, and missing-key recovery after rewind.

## Scope and provenance

- Target sources are the six registered FlipperFormat files at Momentum-Firmware commit `d3f89dfe2ef6b01839201598e9be1590cba80322`; each seed includes per-file Git blob IDs and SHA-256 values and the repository GPL-3.0 license.
- All examples allocate with `flipper_format_string_alloc`; none uses Storage, file/buffered-file allocation, open, write, or close APIs.
- Typed array cases use bool and float only. No integer grammar, integer overflow, Hex, or direct Stream/Strint/Hex API behavior is targeted.
- FuriString is only a temporary output buffer for FlipperFormat string/header reads. Its `furi/core/string.h` and `.c` hashes and the exported `alloc`, `free`, and `get_cstr` symbols are recorded separately in `supporting_dependencies.json`; those files are not target `source_paths` or an assigned task family.
- No trim, split, substring, append, or normalization behavior is targeted through FuriString.
- Candidate behaviors were compared with batch 011 revision 2: these examples add read/header, strict-mode, duplicate-stream traversal/update, comments, typed arrays, append-position, and retry-after-miss contracts rather than repeating its key-presence/count, key-probe cursor, insert-or-update, or delete smoke cases.

No SDK build or runtime test was performed. Pipeline generation and independent semantic review remain required.
