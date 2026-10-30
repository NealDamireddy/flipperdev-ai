# Batch 002 train candidate generation

Generated 24 native Luna-authored candidates, six for each newly assigned train family: message queues, path helpers, argument parsing, and string-to-integer conversion. No Qwen or model API calls were used. Each row has a complete external `application.fam` and C file with an `int32_t` entry point and relevant assertions/cleanup.

## Scenario coverage

| Family | Six scenarios |
|---|---|
| `scale_message_queue` | capacity/item-size/count introspection; FIFO retrieval; full queue nonblocking put; empty queue nonblocking get; reset clears pending items; null put pointer parameter error |
| `scale_path_helpers` | filename stem; extension including leading dot; basename cleanup; dirname cleanup; append normalization; concat replaces preexisting output |
| `scale_argument_parsing` | signed integer plus remainder; repeated-sign error preserving inputs; quoted phrase with remainder; unquoted fallback; exact-width hex bytes; fractional duration and default unit conversion |
| `scale_string_integer` | base-auto hexadecimal; base-auto binary with exact end offset; explicit hexadecimal stopping at punctuation; signed decimal with leading whitespace and end offset; absent-digit error preserving outputs; uint32 overflow preserving outputs |

## Provenance and API grounding

Each row uses only its assigned family’s header and implementation as source paths. Provenance values use the Momentum Firmware pin `d3f89dfe2ef6b01839201598e9be1590cba80322`, GPL-3.0, and the matching blob SHA and content SHA-256 in `data/corpus/manifest.jsonl`. Implementations and declarations were read for expected behavior, and emitted SDK calls were cross-checked against `Momentum-Firmware/targets/f7/api_symbols.csv`. The string integer end offsets and error output preservation assertions follow the exact parser control flow in `lib/toolbox/strint.c`; no outputs are expected to change on those error returns.

Author task: `/root/luna_production_train`. Generator session ID: `01a1894c-a0f5-72f0-a65a-ce26afdba55a` (`CODEX_THREAD_ID`).

These are generation candidates only. They have not been compiled or independently reviewed; no acceptance or runtime/device behavior is claimed.

## Revision 2 serialization correction

The original `train_candidates.jsonl` remains unchanged as raw generation evidence, and prior rejection evidence is preserved. In `train_candidates_revision2.jsonl`, all 24 rows retain their IDs, splits, generator metadata, provenance, prompts, task family, and answer code except for correction of one malformed duplicated `#include` directive in each C source. The intended SDK header directive is now emitted exactly once. The scratch generator was corrected to avoid prefixing an already complete include directive. A structural scan confirmed that every C include line begins with a valid angle-bracket or quoted include form. No build was run; the reviewer will freshly build and review revision 2.

## Revision 3 include correction

`train_candidates_revision3.jsonl` is copied from revision 2. The only content change is adding `#include <furi.h>` before `lib/toolbox/strint.h` in the six `scale_string_integer` C files so `UNUSED` and `furi_check` are declared. The other 18 rows, all candidate IDs, prompts, code, provenance, splits, and metadata are byte-for-byte equivalent at the row field level. The generator helper now emits that header for future string-integer examples. Include structure was checked; no SDK build was run.
