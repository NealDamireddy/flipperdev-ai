# Milestone 2 review snapshot — October 28, 2026

**Verdict at the reviewed commit: implemented and reproducible, but not ready for an unqualified completion sign-off.** The reviewed pipeline reproduced the documented corpus and index statistics; all 21 tests present at that commit passed. Confirmed defects weakened SDK compatibility, version enforcement, symbol resolution, context assembly, and the evaluation used to justify completion.

**How to use this review:** It is a dated evidence record for RAG commit `8733af0`, not a live status tracker. Give each finding its own fix and regression check, then rerun `make gate-2` and record the new result in the relevant ticket. Compare with the [master plan's current map](TRAINING_AND_FINETUNING_MASTER_PLAN.md#current-execution-map-october-28-2026) and [implementation checklist](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) before changing the Milestone 2 status. The benchmark JSON below preserves the original comparison; do not overwrite it with a corrected run.

An untracked `src/flipperdev/harness/` directory appeared during the review. It was left untouched and is outside this Milestone 2 snapshot.

## Specification used

At the time of review, the two reference documents used different milestone names:

- [Master plan §8](TRAINING_AND_FINETUNING_MASTER_PLAN.md#8-milestone-2-implementation-record-subsystem-a-firmware-knowledge-base--hybrid-rag) defines Milestone 2 as the firmware knowledge base and hybrid RAG, with ten acceptance criteria. This remains the acceptance checklist for this review.
- The earlier implementation-plan checklist called Milestone 2 reverse-prompt distillation and sanitization. That work is now [Milestone 5](IMPLEMENTATION_PLAN.md#milestone-5--verified-pilot-dataset-planned); its teacher pipeline, sanitizer, ChatML export, and dry run remain planned.
- Master plan §4.1 retains broader proposals—cross-encoder reranking, automatic retrieval of referenced types, nDCG, and a 100-query benchmark. The current 60-query benchmark follows the revised Milestone 2 checklist; the broader items are assigned to later expansion in the aligned execution map.

## Findings, ordered by priority

1. **[P1] Export-only retrieval returns explicitly private APIs.**

   [lexical_index.py:485](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/lexical_index.py:485>) accepts an exported header as an alternative to an exported symbol. The same predicate occurs in BM25 and [dense retrieval](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/hybrid_index.py:222>). Reproduction: `LexicalRetriever().search("storage_dir_rewind", require_exported=True, top_k=1)` returns that function with `export_status="private"`. The index contains 300 chunks combining a private symbol with the exported-header flag. The filename branch at lexical_index.py:516 also omits the export filter entirely: an exact `subghz_i.h` query returns unlisted, non-exported chunks even with `require_exported=True`.

   This can recommend APIs unavailable to external FAPs, defeating criterion 4. Use one compatibility predicate across all channels: explicitly private functions/variables must be excluded; header availability should permit appropriate types/macros without overriding symbol privacy. Test both symbol and filename queries.

2. **[P1] The chunker accepts manifests from unapproved revisions.**

   [structural_chunker.py:875](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/structural_chunker.py:875>) loads the active pin but uses it only to locate repositories. It never compares record revisions or pin versions with that configuration, or verifies that a blob belongs to the claimed path at that commit. A two-record manifest with revision set to forty zeroes and `pin_version=999` successfully produced 17 chunks. In normal operation, changing the firmware pin without regenerating the manifest likewise leaves the old revision accepted. The lexical builder/retriever does not reject it either; the separate benchmark can report a mismatch after retrieval.

   Criterion 9 needs enforcement at ingestion/index loading, not solely a reporting metric. Validate repository keys, active revisions, pin version, path-to-blob membership, and API version before publishing outputs, and reject stale indexes when opening them.

3. **[P1] Dense caches are unrelated to the current corpus or SQLite index.**

   [hybrid_index.py:118](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/hybrid_index.py:118>) reuses any NPZ file with the model-derived filename. It stores/checks no corpus fingerprint, formatter version, firmware pin, or model artifact revision. A cache containing an obsolete chunk ID was accepted even when its configured SQLite database did not exist. After a pin change, old vector IDs will miss the rebuilt SQLite rows and be silently discarded; after a formatting change, stale embeddings can remain attached to current IDs.

   Persist a fingerprint covering selected chunk IDs/content, firmware revision, embedding format, and model identity; compare it before reuse. Rebuild or fail clearly on mismatch. This affects criteria 6, 7, and 9.

4. **[P2] Matching header basenames fabricates SDK export compatibility.**

   [structural_chunker.py:95](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/structural_chunker.py:95>) considers every header with an exported header's basename exported. There are 19 matches outside the explicit header table in this corpus. For example, `applications/debug/subghz_test/protocol/math.h` inherits export status from `lib/subghz/blocks/math.h`, and the NFC app's `helpers/protocol_support/emv/emv.h` inherits it from `lib/nfc/protocols/emv/emv.h`.

   Use exact repository paths or an explicitly verified SDK relocation map. A shared basename is insufficient evidence. Fix this independently of finding 1 because the incorrect flag also affects dense corpus selection and ranking.

5. **[P2] Benchmark relevance accepts the wrong symbol from the correct file.**

   [benchmark.py:622](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/benchmark.py:622>) returns true for a matching path before checking the required symbols. A hit defining `furi_timer_free` is therefore scored correct for EX_01, which asks for `furi_timer_alloc` and its parameters. This invalidates the claimed exact-symbol success guarantee even though the current exact retriever may return the correct symbol.

   Require the requested symbol and appropriate declaration for exact-symbol queries, and score discovery queries against the requested relationship. Also, the values labeled `recall_at_k` are binary query hit rates, rather than fractions of relevant items retrieved; name or define these metrics accurately. Re-evaluate model selection after correcting the scorer.

6. **[P2] Four benchmark ground-truth paths do not exist in the corpus.**

   The incorrect paths occur in [MC_05](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/benchmark.py:521>), [MC_08](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/benchmark.py:554>), and [MC_11](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/benchmark.py:587>). The BLE source is `ble_beacon_app.c`, not `example_ble_beacon.c`; both JavaScript example paths omit the `Scripts/Examples/` directory; `documentation/file_formats/FlipperFormat.md` is absent. Correct retrieval of the actual BLE and JS examples can be marked incorrect, and the unreachable paths depress path-coverage scores.

   Validate every ground-truth path and symbol against the pinned corpus before evaluation, then correct the annotations. The 50/10 split and category counts are valid, but the benchmark is not yet a reliable acceptance oracle.

7. **[P2] External variable declarations are treated as complete header definitions.**

   [structural_chunker.py:712](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/structural_chunker.py:712>) groups global variables with types/macros, while the resolution branch at line 770 marks them `header_only_inline` when no implementation is found. A minimal `extern int only_declared;` reproduces this; the actual corpus contains 37 extern-variable chunks with that status. Conversely, `gpio_ext_pa7`, an exported `const GpioPin` variable with a definition, is labeled `symbol_kind="function"` by the branch at line 793.

   Preserve symbol kind and distinguish extern declarations from definitions. Missing variable definitions must remain unresolved. Criterion 3's counts currently overstate trustworthy resolution.

8. **[P2] Markdown line ranges overlap and cause valid context to be discarded.**

   [structural_chunker.py:598](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/structural_chunker.py:598>) calculates an inclusive end line from the exclusive start of the next section. The generated corpus has 528 adjacent Markdown section pairs sharing a boundary line. The first two sections of `applications/ReadMe.md` are labeled `L1-L3` and `L3-L23`; assembling both with a 20,000-token budget retains only one because overlap deduplication rejects the other.

   Compute ranges from the actual retained section text with correct exclusive-end handling, and test adjacent-section assembly. This affects provenance accuracy and criterion 7, despite passing the current presence-only provenance checks.

9. **[P2] Macro coalescing merges mutually exclusive preprocessor branches.**

   [structural_chunker.py:407](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/structural_chunker.py:407>) checks proximity but not conditional guards before merging macros. `#ifdef FOO / #define X 1 / #else / #define Y 2 / #endif` becomes a single chunk defining both X and Y with only the FOO guard. Its content spans a branch boundary without preserving the full surrounding conditional.

   Only merge macros within the same conditional branch and preserve enclosing guards. Add a fixture with `#if/#elif/#else` to prevent false structural evidence.

10. **[P2] Context assembly does not guarantee its declared token budget.**

    [hybrid_index.py:430](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/hybrid_index.py:430>) truncates the first block, appends a marker, and does not recheck the limit. With an ordinary retrieved hit, budgets 0, 1, and 10 produce reported totals of 8, 9, and 16 respectively. For larger budgets, `ceil(characters/4)` is only an estimate; it cannot guarantee the target model's token count, and the rendered separators are not counted.

    Validate the budget, account for markers/separators, and use the consuming model's tokenizer for a strict limit, or explicitly narrow the contract to an estimate. Test the rendered context rather than only its self-reported total.

11. **[P2] Reported cold-start measurements reuse initialized retrievers.**

    [hybrid_index.py:510](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/src/flipperdev/rag/hybrid_index.py:510>) builds/loads each dense index before calling the evaluator. Hybrid evaluation then reuses the embedder warmed by the dense evaluation; lexical modes also share a connection. The evaluator supports `cold_start_fn`, but these call sites do not supply it. A fresh build initializes the embedding model during index creation, outside the reported cold timing entirely.

    Measure index loading/model initialization plus first retrieval with a fresh retriever or subprocess per stage, separately from index construction and warm queries. Current warm figures are useful; current “cold” figures do not establish criterion 10's cold-start guarantee.

## Acceptance matrix

| Revised criterion | Assessment | Evidence / limitation |
| --- | --- | --- |
| 1. Structural parsing | Partial | All 2,619 records processed; 27,394 chunks reproduced. Conditional macro boundaries are mishandled. 698 files have parser errors; the persisted summary identifies only a 25-file sample. |
| 2. Provenance | Partial | Expected commits and metadata are present in the current output; Markdown ranges are not consistently exact. |
| 3. Symbol resolution | Partial | 28,735 links reproduced; extern declarations and variable kinds are incorrectly resolved. |
| 4. API compatibility | Fails guarantee | CSV counts reproduce, but false exported headers and private-function leakage undermine FAP compatibility. |
| 5. Lexical baseline | Operational | Exact and BM25 retrieval run; claimed exact-symbol accuracy needs a corrected scorer. |
| 6. Dense retrieval | Implemented; evaluation qualified | Both candidate models can be evaluated. Cache validity and benchmark annotations/scoring need correction. |
| 7. Hybrid/context | Partial | RRF operates; context loses adjacent sections and does not guarantee the stated token budget. |
| 8. Categorized benchmark | Partial | 50 dev + 10 held-out queries, all four categories; four nonexistent truth paths and permissive relevance. |
| 9. Firmware integrity | Current snapshot passes; enforcement fails | Current chunks use the approved two commits and exactly 15 OFW documentation files. Stale input revisions and vector caches are accepted. |
| 10. Latency | Partial | Warm queries are measurable; initialization is excluded/reused in reported cold measurements. |

## Verification performed

- Ran `.venv/bin/python -m pytest -q`: **21 passed in 3.37 seconds**, including positive and negative uFBT builds.
- Rebuilt the corpus, structural chunks, symbol links, and SQLite index in an isolated temporary directory, leaving existing `data/` artifacts untouched.
- Reproduced **2,619 records**, **13,833,666 bytes**, **399,473 lines**, **27,394 chunks**, **28,735 symbol links**, **3,190 exported symbols**, **1,149 private symbols**, and **335 exported-header table entries**.
- Reproduced corpus digest `47a5f7af0a575780a5d7f07aa9ee5e4bcf987b3c3dca1094642e55a1c8941dd5` and chunk digest `80774d7b7f473cadaba433fdfde1403ef3f7905cfa99c87eb3edad51b0fbd30a` exactly. These verify repeatability of the current algorithms, not correctness of all extracted metadata.
- Independently exercised export filtering, header collisions, invalid revisions, stale vector loading, wrong-symbol relevance, missing ground-truth paths, extern resolution, preprocessor boundaries, adjacent-section assembly, and small token budgets.
- Regenerated both 5,040-chunk dense indexes from the rebuilt SQLite database, then reran all lexical, dense, hybrid, dev, and held-out evaluations. Both vector indexes reported `loaded_from_cache=false`; existing downloaded embedding model files were reused. Fresh hybrid provenance checks passed.

The [fresh benchmark output](</Users/nealdamireddy/Documents/ChatGPT/flipper zero/MILESTONE_2_BENCHMARK_REVIEW.json>) reproduces the documented quality scores using the current, flawed scorer:

| Mode | Split | Reported R@5 | Reported R@10 | MRR@10 | Warm P95 |
| --- | --- | --- | --- | --- | --- |
| Lexical + exact | Dev, 50 queries | 0.720 | 0.820 | 0.6773 | 17.05 ms |
| BGE-small hybrid | Dev, 50 queries | 0.840 | 0.920 | 0.6969 | 28.47 ms |
| MiniLM hybrid | Dev, 50 queries | 0.840 | 0.880 | 0.6904 | 24.59 ms |
| Lexical + exact | Held out, 10 queries | 0.800 | 0.900 | 0.7625 | 47.67 ms |
| BGE-small hybrid | Held out, 10 queries | 0.800 | 0.900 | 0.6625 | 28.16 ms |

BGE-small remains the selected candidate. The dev improvement reproduces, but the held-out comparison does **not** demonstrate a retrieval-quality improvement over lexical: R@5 and R@10 tie, and hybrid MRR is lower. Ten queries are too few to establish a reliable generalization claim. Latencies are observations on this machine, not portable guarantees; the cold-start caveat in finding 11 still applies.

The tests present at the reviewed commit explain why these defects survived: several assertions inspected generated summaries or stored benchmark JSON, the dense-value test skipped when that JSON was missing, and only one small C example tested structural/resolution behavior. The current README and Makefile now document artifact generation and the `rag` extra.

## Recommended completion gate

Fix revision/cache enforcement and SDK compatibility first. Correct the structural/context defects and benchmark annotations/scorer, add regression coverage for these reproductions, then rebuild and rerun both candidate models with genuine cold-start measurements. Update the completion table and model-selection claims from those corrected results. The broader §4.1 features and the older distillation milestone should be explicitly marked deferred or assigned to a named later milestone.
