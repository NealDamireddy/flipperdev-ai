# Batch 004 train candidates

Generated 34 new native Luna-authored synthesis candidates across six existing TRAIN families. No Qwen or model API calls were used. Every row includes a full external `application.fam` and C entry point, complete source/manifest provenance, GPL-3.0, and the current author `CODEX_THREAD_ID`. C include syntax and SDK symbol spellings were structurally checked against the pinned F7 export list. No SDK build was run.

## Scenarios

| Family | Count | New behavior coverage |
|---|---:|---|
| `v2_furi_string_builder` | 9 | starts-with positive/negative; case-insensitive compare; character search from offset; positional span replacement; custom-character trim; middle slice; independent copy mutation; ownership move; indexed character update |
| `scale_message_queue` | 4 | finite timeout on empty receive; finite timeout on full send; null receive parameter error; typed struct payload round trip |
| `scale_path_helpers` | 5 | filename extension toggle; bounded extension buffer; reset output when extension absent; ASCII path acceptance; root-level dirname edge |
| `scale_argument_parsing` | 6 | floating exponent token; empty word failure; partial invalid hex pair; uppercase hour suffix; negative and unsupported duration rejection; direct hex-pair helper |
| `scale_string_integer` | 5 | UINT64_MAX; uint16 upper bound and overflow; base-zero octal; negative unsigned sign error; int64 value outside int32 range |
| `scale_hex_conversion` | 5 | direct nibble validation; unmatched trailing nibble; odd-length uppercase encoding; later malformed byte pair; invalid final pair in uint64 parsing |

The design emphasizes APIs and boundaries not represented by the reviewed Batch 001 training export or Batch 002 synthesis set. The repair candidates in Batch 003 reuse parent answers and were treated as repair trajectories rather than new synthesis prompts. The submitted applications remain source-grounded examples; no runtime/device behavior is claimed.

## Scope and diversity limits

I did not add examples for `scale_crc32_calculation`, `scale_varint_encoding`, or mutex synchronization: the previously accepted candidates already cover the useful buffer/packing/acquire-release behaviors, and further examples based only on changed constants or equivalent chunk splits would be repetitive. I also left out `scale_simple_array` because normal use depends on opaque allocation state whose initialization semantics need independent review before writing reliable examples. `scale_message_queue`, path, argument, string-integer and hex APIs still offered distinct operations or boundaries, so these are the families represented here. No validation/test family sources or unregistered source paths were used.

If another train-only batch is needed, review whether the existing `scale_simple_array` source supports a safe custom-config lifecycle, and consider a file-backed `crc32_calc_file` scenario only with an isolated fixture and fully verified Storage APIs. Those would add behavior beyond the currently safe examples; they were not included here.
