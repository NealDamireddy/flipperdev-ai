# IMPLEMENTATION PLAN: Flipper Zero Specialized Heretic LLM & Multi-Agent `ufbt` Harness

> [!IMPORTANT]
> **Phase 1 Deliverable (Plan Only):** No application code, build pipelines, or training scripts have been executed. Review the workspace audit findings, architectural design, dataset/cost projections, and milestone checklist below, then confirm to proceed to Phase 2.

---

## 1. Workspace & Firmware Repository Audit

Both firmware repositories were audited in `/Users/nealdamireddy/Documents/ChatGPT/flipper zero`.

### 1.1 Repository Roots
- **Primary Source of Truth (Momentum):** [`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware)
- **Fallback Documentation Source (OFW):** [`flipperzero-firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware)

### 1.2 Target Directory Breakdown (`Momentum-Firmware` vs. `flipperzero-firmware`)

| Target Directory | Repo | Total Files | Total Size | Code/Doc Size | `.fam` | `.c` | `.h` | `.cpp` | `.js` | `.md` | Role in Pipeline |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| [`applications/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/applications) | Momentum | 1,830 | 9.15 MB | 6.18 MB | 91 | 857 | 460 | 12 | 30 | 13 | **Include (Bucket A & C)** |
| `applications/` | OFW | 1,570 | 7.17 MB | 4.86 MB | 88 | 718 | 408 | 12 | 24 | 10 | Skip (superseded by Momentum) |
| [`applications/examples/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/applications/examples) | Momentum | 82 | 0.14 MB | 0.14 MB | 15 | 37 | 14 | 1 | 0 | 6 | **Include (Bucket A)** |
| [`applications/examples/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware/applications/examples) | OFW | 82 | 0.14 MB | 0.14 MB | 15 | 37 | 14 | 1 | 0 | 6 | Identical to Momentum (0 missing files) |
| [`applications/system/js_app/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/applications/system/js_app) | Momentum | 145 | 0.56 MB | 0.43 MB | 1 | 43 | 21 | 3 | 26 | 4 | **Include (Bucket C - JS SDK & C bindings)** |
| [`applications_user/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/applications_user) | Momentum | 2 | 46 B | 46 B | 0 | 0 | 0 | 0 | 0 | 1 | **Include (Target workspace for `ufbt` apps)** |
| [`furi/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/furi) | Momentum | 54 | 0.26 MB | 0.26 MB | 0 | 22 | 31 | 0 | 0 | 0 | **Include (Bucket B - OS primitives)** |
| [`furi/core/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/furi/core) | Momentum | 49 | 0.25 MB | 0.25 MB | 0 | 20 | 29 | 0 | 0 | 0 | **Include (Bucket B - Core RTOS/EventLoop)** |
| [`targets/f7/furi_hal/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/targets/f7/furi_hal) | Momentum | 81 | 0.68 MB | 0.68 MB | 0 | 52 | 29 | 0 | 0 | 0 | **Include (Bucket B - STM32WB55 HAL)** |
| [`lib/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib) (All subdirs) | Momentum | 983 | 37.61 MB | 37.59 MB | 0 | 433 | 512 | 1 | 0 | 1 | **Filter strictly by subdirectory (see §1.3)** |
| [`lib/subghz/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/subghz) | Momentum | 236 | 1.95 MB | 1.95 MB | 0 | 112 | 123 | 0 | 0 | 0 | **Include (Bucket C - 94 C/95 H protocol files)** |
| [`lib/nfc/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/nfc) | Momentum | 224 | 1.29 MB | 1.29 MB | 0 | 93 | 130 | 0 | 0 | 0 | **Include (Bucket C - NFC stack & protocols)** |
| [`lib/infrared/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/infrared) | Momentum | 56 | 0.18 MB | 0.18 MB | 0 | 31 | 24 | 0 | 0 | 0 | **Include (Bucket C - IR encoder/decoder)** |
| [`lib/toolbox/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/toolbox) | Momentum | 95 | 0.34 MB | 0.33 MB | 0 | 43 | 50 | 0 | 0 | 0 | **Include (Bucket C - Streams, args, CRC, bit_buffer)** |
| [`documentation/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/documentation) | Momentum | 94 | 1.38 MB | 0.27 MB | 0 | 0 | 0 | 0 | 0 | 65 | **Include (Bucket C - 65 `.md` guides)** |
| [`documentation/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware/documentation) | OFW | 106 | 3.84 MB | 0.28 MB | 0 | 0 | 0 | 0 | 0 | 67 | **Include 15 `.md` files missing in Momentum** |
| [`assets/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/assets) | Momentum | 2,013 | 1.07 MB | 0.01 MB | 0 | 3 | 0 | 0 | 0 | 3 | **Exclude (Bloat)** |
| [`lib/fatfs/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/fatfs) | Momentum | 15 | 2.13 MB | 2.13 MB | 0 | 9 | 5 | 0 | 0 | 0 | **Exclude (Bloat)** |
| [`lib/stm32wb_copro/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/stm32wb_copro) | Momentum | 0 | 0.00 MB | 0.00 MB | 0 | 0 | 0 | 0 | 0 | 0 | **Exclude (Empty submodule / Bloat)** |
| [`lib/FreeRTOS-Kernel/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib/FreeRTOS-Kernel) | Momentum | 0 | 0.00 MB | 0.00 MB | 0 | 0 | 0 | 0 | 0 | 0 | **Exclude (Empty submodule / Bloat)** |
| [`site_scons/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/site_scons) | Momentum | 7 | 0.02 MB | 0.00 MB | 0 | 0 | 0 | 0 | 0 | 0 | **Exclude (Build tooling)** |
| [`scripts/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/scripts) | Momentum | 151 | 1.42 MB | 0.01 MB | 1 | 1 | 0 | 0 | 0 | 5 | **Exclude (Host scripts)** |

### 1.3 Three High-Impact Audit Discoveries

1. **Hidden 29.73 MB Font Bloat inside `lib/u8g2/`:**
   - Auditing [`Momentum-Firmware/lib/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/lib) revealed that `lib/u8g2/` alone consumes **29.73 MB (31,177,411 bytes)** across 23 files (primarily giant C byte-array font lookup tables).
   - **Action:** Add `lib/u8g2/` and `lib/cmsis_core/` (0.40 MB vendor headers) to the strict exclusion filter alongside `lib/fatfs/` (2.13 MB). Conversely, lightweight Flipper-native libraries in `lib/` (`lib/lfrfid/`, `lib/ibutton/`, `lib/flipper_format/`, `lib/drivers/`, `lib/digital_signal/`, `lib/bit_lib/`, `lib/one_wire/`, `lib/momentum/`, `lib/mjs/`) total only **1.41 MB** and provide high-value hardware/protocol context.
2. **Momentum's `applications/` App Count & Uninitialized `applications/external` Submodule:**
   - Momentum's [`applications/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/applications) contains **91 `application.fam` files** defining **257 `App()` entries** (186 of which are `EXTERNAL`, `APP`, `MENUEXTERNAL`, or `PLUGIN` targets across `main/`, `system/`, `services/`, `debug/`, `settings/`, `examples/`, and `drivers/`).
   - Notably, `Momentum-Firmware/applications/external` is configured in [`.gitmodules`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/.gitmodules#L1-L3) to point to `https://github.com/Next-Flip/Momentum-Apps.git`, which is currently uninitialized (0 files). Initializing that single submodule (`git -C Momentum-Firmware submodule update --init --depth 1 applications/external`) will immediately populate ~90+ curated third-party Momentum `.fap` apps locally for both the **Tier 1 Scout Index** and **Bucket A Distillation**.
3. **15 Official Firmware Documentation Files Missing in Momentum:**
   - While `applications/examples/` is byte-for-byte identical between Momentum and OFW (82 files, 15 `.fam` manifests), [`flipperzero-firmware/documentation/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware/documentation) contains **15 markdown files** removed from Momentum:
     - **App Development Tutorials (4 files, 21.8 KB):** `app_dev/app_dev_your_first_app_in_c.md`, `app_dev/app_dev_gui.md`, `app_dev_furi_api.md`, `app_dev_debugging_faps.md`
     - **Hardware & Protocol Test Specifications (11 files, 60.0 KB):** `testing/*_test_cases.md`
   - **Action:** The extraction script will pull these 15 `.md` files from `flipperzero-firmware/documentation/` while sourcing all other code and docs exclusively from `Momentum-Firmware/`.

---

## 2. Proposed Project Directory Architecture

All project code will live cleanly inside `/Users/nealdamireddy/Documents/ChatGPT/flipper zero/` without polluting the firmware source trees:

```text
/Users/nealdamireddy/Documents/ChatGPT/flipper zero/
├── IMPLEMENTATION_PLAN.md
├── pyproject.toml                       # Dependencies: fastmcp, httpx, pydantic, tree-sitter, datasets, etc.
├── .env.example                         # Teacher API keys (OPENAI_API_KEY / ANTHROPIC_API_KEY), GITHUB_TOKEN
├── configs/
│   ├── extraction_config.yaml           # Include/exclude globs, bucket weights (60/25/15), chunk token limits
│   ├── distillation_prompts.yaml        # System/user reverse-prompt templates per bucket + sanitization regexes
│   ├── qlora_unsloth_config.yaml        # Qwen2.5-Coder-14B/7B, NF4, r=32, alpha=32, max_seq_length=8192
│   ├── heretic_config.yaml              # heretic-llm Optuna directional ablation & KL divergence thresholds
│   ├── Modelfile.flipper-heretic        # Ollama deployment config (system prompt, stop tokens, temp=0.15)
│   └── vllm_serve.yaml                  # Cloud GPU vLLM OpenAI-compatible server launch config
├── src/
│   ├── data_pipeline/
│   │   ├── __init__.py
│   │   ├── audit_and_extract.py         # Walks Momentum (+ OFW doc diff), applies bloat filter, builds raw manifest
│   │   ├── fam_parser.py                # AST-parses Python-syntax application.fam files into structured AppManifest objects
│   │   ├── chunker.py                   # Groups .fam + .c/.h per app (Bucket A), headers (Bucket B), protocols/JS (Bucket C)
│   │   ├── reverse_distill.py           # Async teacher LLM client generating prompts + architectural walkthroughs
│   │   ├── sanitize_dataset.py          # Strips refusals, disclaimers, and "// ... rest of code" truncations
│   │   └── export_chatml.py             # Formats verified pairs into ShareGPT / ChatML train.jsonl & val.jsonl
│   ├── training/
│   │   ├── train_qlora_unsloth.py       # Unsloth + SFTTrainer (r=32, alpha=32, 7 linear modules, train_on_responses_only)
│   │   ├── merge_fp16.py                # Merges LoRA adapters into standalone 16-bit safetensors checkpoint
│   │   ├── run_heretic.sh               # Executes `heretic ./merged_flipper_fp16` + evaluates refusal vs coding retention
│   │   └── export_gguf.sh               # Converts abliterated checkpoint to Q4_K_M and Q5_K_M GGUF + registers Ollama model
│   └── harness/
│       ├── __init__.py
│       ├── mcp_server.py                # Unified FastMCP server exposing Scout & Builder tools to Claude/Cursor/Agents
│       ├── models.py                    # Pydantic schemas for AppManifest, ScoutDigest, CompilerDiagnostic, BuildState
│       ├── scout/
│       │   ├── __init__.py
│       │   ├── local_catalog_index.py   # Tier 1: Parses all local Momentum application.fam & C/H symbol headers into SQLite FTS5
│       │   ├── official_catalog_sync.py # Tier 2: Indexes flipperdevices/flipper-application-catalog manifest.yml files
│       │   ├── github_live_search.py    # Tier 3: Queries GitHub Code/Repo API (filename:application.fam, UberGuidoZ, etc.)
│       │   └── repo_digest.py           # Implements `fetch_community_tool`: shallow-clones to .reference_cache/ & scores action
│       └── builder/
│           ├── __init__.py
│           ├── header_search.py         # Implements `search_momentum_headers` (exact struct/fn signature lookup in furi & furi_hal)
│           ├── app_scaffolder.py        # Implements `scaffold_and_write_app` in active workspace / applications_user/
│           ├── ufbt_compiler.py         # Implements `compile_with_ufbt` + GCC error regex parser (`file:line:col: error:`)
│           ├── self_healing_loop.py     # State machine: Scout -> Plan -> Write/Fork -> ufbt Compile -> Fix -> USB Deploy
│           └── usb_deployer.py          # Implements `deploy_to_flipper_usb` (`ufbt launch` / serial CLI check)
├── data/                                # Generated artifacts (gitignored)
│   ├── raw_chunks/                      # Extracted ground-truth code bundles per bucket
│   ├── distilled/                       # Teacher-generated reverse prompts + explanations
│   ├── final_jsonl/                     # Sanitized ChatML train.jsonl and eval.jsonl
│   └── catalog_index.sqlite             # Fast local SQLite FTS5 index for Scout Tier 1 & Tier 2 + Momentum headers
├── .reference_cache/                    # Shallow-cloned community repos managed by Scout Agent (gitignored)
└── tests/
    ├── test_fam_parser.py
    ├── test_bloat_filter.py
    ├── test_sanitizer.py
    ├── test_scout_index.py
    └── test_ufbt_error_parser.py
```

---

## 3. Scout Discovery Index & Multi-Tier API Flow

```mermaid
flowchart TD
    UserReq["User Request (e.g., 'Build a Sub-GHz rolling-code analyzer or ESP32 UART bridge')"] --> Scout["Agent 1: The Scout (Community Tool Discovery)"]
    
    subgraph ScoutTiers["3-Tier Discovery Engine"]
        T1["Tier 1: Local Momentum Index (SQLite FTS5)<br/>257 App() defs in Momentum + Momentum-Apps submodule"]
        T2["Tier 2: Official Flipper App Catalog<br/>Cached manifest.yml index -> Upstream GitHub URL + Commit SHA"]
        T3["Tier 3: Live GitHub & Curated Search<br/>GitHub API (`filename:application.fam`, `topic:flipper-application`, UberGuidoZ)"]
        T1 --> T2 --> T3
    end

    Scout --> ScoutTiers
    ScoutTiers --> Fetch["`fetch_community_tool` (Shallow Clone to `.reference_cache/`)"]
    Fetch --> Decision{"Scout Action Score"}

    Decision -- "Score >= 0.85 (Exact Match)" --> Direct["DIRECT_BUILD<br/>Compile existing repo directly with `ufbt`"]
    Decision -- "0.50 <= Score < 0.85 (Partial Match)" --> Fork["FORK_AND_ADAPT<br/>Copy repo to workspace & extend with Heretic Builder"]
    Decision -- "Score < 0.50 (API/Driver Reference)" --> Ref["REFERENCE_ONLY<br/>Extract HAL/driver snippets as context for fresh app"]

    Direct --> UFBT["`compile_with_ufbt` (Momentum SDK Gate)"]
    Fork --> Builder["Agent 2: Heretic Builder LLM"]
    Ref --> Builder
    Builder --> Scaffold["`scaffold_and_write_app` + `search_momentum_headers`"]
    Scaffold --> UFBT
    UFBT -- "GCC Errors Found" --> ParseErr["Parse `file:line:col` + Lookup Exact Header Signature"]
    ParseErr --> Builder
    UFBT -- "0 Errors (.fap built)" --> Deploy["`deploy_to_flipper_usb` (`ufbt launch`)"]
```

### 3.1 Tier 1: Local Momentum Catalog & Header Index (`local_catalog_index.py`)
- **AST-Based `application.fam` Parser:** Because `application.fam` files use Python call syntax (`App(appid=..., name=..., apptypes=..., fap_category=..., requires=[...], sources=[...], fap_libs=[...])`), we use Python's `ast.parse()` (zero `eval()` risk) to extract every `App()` declaration in [`Momentum-Firmware/applications/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/applications) (and `applications/external/` once submodule is initialized).
- **Source & Symbol Extraction:** For each app, the indexer extracts all `#include` headers, `furi_record_open(...)` records used (`RECORD_GUI`, `RECORD_NOTIFICATION`, `RECORD_STORAGE`, `RECORD_DIALOGS`), HAL calls (`furi_hal_subghz_*`, `furi_hal_nfc_*`, `furi_hal_uart_*`, `furi_hal_spi_*`), and top-level function names.
- **SQLite FTS5 Storage (`data/catalog_index.sqlite`):** Stores `apps_fts` (searchable by `appid`, `name`, `fap_category`, `fap_description`, `hal_apis`, `summary`) and `headers_fts` (every public function prototype, `struct`, `enum`, and Doxygen comment from `furi/` and `targets/f7/furi_hal/`). Query latency is **< 5 ms**.

### 3.2 Tier 2: Official Flipper Application Catalog Index (`official_catalog_sync.py`)
- Shallow-clones `https://github.com/flipperdevices/flipper-application-catalog.git` (`--depth 1`) into `.reference_cache/_catalog/` on first run (and refreshes on a 24-hour TTL).
- Parses every `applications/<category>/<appid>/manifest.yml` to extract:
  - `id`, `name`, `short_description`, `description`, `category`
  - `sourcecode.location.origin` (upstream GitHub repo URL) and `sourcecode.location.commit_sha`
- Upserts all 600+ community catalog manifests into the local SQLite FTS5 table (`catalog_fts`).

### 3.3 Tier 3: Live GitHub & Curated Community Search (`github_live_search.py`)
- Triggered when Tiers 1 & 2 do not return a high-confidence match, or when searching for specialized hardware bridges (ESP32 Marauder, nRF24, CC1101 external modules) or `.js` scripts.
- Executes parallel GitHub REST API queries (authenticated via `GITHUB_TOKEN`):
  1. **Code Search:** `q=<keywords>+filename:application.fam`
  2. **Repository Search:** `q=<keywords>+topic:flipper-application` or `topic:flipper-zero`
  3. **Curated High-Signal Repos:** Scoped searches against `Next-Flip/Momentum-Apps`, `UberGuidoZ/Flipper`, `jamisonderek/flipper-zero-tutorials`, and `0xchocolate/flipperzero-wifi-marauder`.

### 3.4 Scoring, Caching, and `fetch_community_tool` Digest (`repo_digest.py`)
- **Shallow Clone & Cache:** Matching remote repositories are cloned with `git clone --depth 1 <repo_url> .reference_cache/<owner>__<repo>` (pinned to `commit_sha` if from Tier 2).
- **Validation & Ranking Formula:**
  $$S = 0.35 \cdot \text{BM25}_{\text{intent}} + 0.25 \cdot \text{HAL}_{\text{overlap}} + 0.20 \cdot \text{SDK}_{\text{compat}} + 0.20 \cdot \text{Completeness}$$
  where:
  - $\text{BM25}_{\text{intent}}$: Normalized keyword/semantic match on app description and source identifiers.
  - $\text{HAL}_{\text{overlap}}$: Jaccard overlap between requested hardware peripherals (e.g., UART, Sub-GHz, NFC, GPIO) and `#include <furi_hal_*.h>` found in repo.
  - $\text{SDK}_{\text{compat}}$: Checks for modern Furi/Momentum API compatibility (penalizes deprecated OFW APIs like legacy `ValueMutex` or removed `furi_hal_uart_init` signatures).
  - $\text{Completeness}$: Verifies valid `application.fam` + existing `entry_point` C function or standalone `.js` file.
- **Action Recommendation Rules:**
  - `DIRECT_BUILD` ($S \ge 0.85$ and SDK-compatible): Ready to compile via `ufbt` and deploy immediately.
  - `FORK_AND_ADAPT` ($0.50 \le S < 0.85$): Copies the cached repo into the active build workspace and provides a file-by-file modification brief to the Heretic Builder.
  - `REFERENCE_ONLY` ($S < 0.50$): Extracts relevant working C functions (e.g., UART/SPI initialization, ViewDispatcher boilerplate, SubGhzWorker setup) into a compact context block (< 2,500 tokens) for the Heretic Builder to write a new app from scratch.

---

## 4. Dataset Volume, Token Count & API Cost Estimation

### 4.1 Ground-Truth Source Inventory (Post-Bloat Filter)
From our workspace audit of `Momentum-Firmware` (+ the 15 missing OFW `.md` docs):
- **Bucket A Raw Pool (`applications/` excluding `js_app`):** 91 `application.fam` files (257 `App()` defs), 814 `.c` files, 439 `.h` files, 9 `.cpp` files = **6.02 MB** (~1.50M raw code tokens). *(Note: If we initialize the `applications/external` Momentum-Apps submodule in Phase 2, this pool expands by ~90 additional community `.fap` apps).*
- **Bucket B Raw Pool (`furi/` + `targets/f7/furi_hal/`):** 60 `.h` headers (193.7 KB, ~48.4K tokens) + 74 `.c` implementation files (801.4 KB, ~200.3K tokens) = **0.95 MB** (~248.7K raw code tokens).
- **Bucket C Raw Pool (`lib/subghz/`, `lib/nfc/`, `lib/infrared/`, `lib/toolbox/`, `js_app/examples/`, `documentation/`):** 606 radio/toolbox `.c`/`.h` files (3.94 MB), 26 `.js` scripts + 64 `js_app` C plugin files (0.43 MB), and 80 `.md` docs (0.37 MB) = **4.74 MB** (~1.18M raw code tokens).

### 4.2 Reverse-Prompt Distillation Strategy & Row Counts (60% / 25% / 15% Target Split)
To fit within `max_seq_length = 8192` (~6,000 tokens max per ground-truth code payload + ~1,500 tokens for teacher-generated prompt and architectural breakdown) while achieving the exact **60% / 25% / 15%** bucket weighting across multi-angle instruction tasks (full app synthesis, scene/view addition, HAL driver implementation, bugfix/compiler-error repair, and protocol decoding):

| Bucket | Target Weight | Ground-Truth Pairing Strategy | Planned JSONL Rows | Avg Input Tokens / Call (Code + Prompt) | Avg Output Tokens / Call (User Prompt + CoT Explanation) | Total Input Tokens | Total Output Tokens |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: |
| **Bucket A: Complete Native C Apps (`.fap`)** | **60%** | Pair `application.fam` + complete app `.c`/`.h` (or scene/view module slices for multi-scene apps like `subghz`/`nfc`/`lfrfid`). Generate 3 task variations per app unit: (1) Full app creation from spec, (2) Feature/Scene extension, (3) Compiler error self-healing pair. | **1,080 rows** | ~3,200 tok | ~900 tok | 3.46M | 0.97M |
| **Bucket B: Furi OS & STM32WB55 HAL Headers** | **25%** | Pair each of the 60 `furi/` & `furi_hal/` `.h` headers with its corresponding `.c` implementation and real usage call-sites (GPIO, UART pins 13/14 ESP32 bridge, SPI, I2C, CC1101, ST25R3916, `FuriStreamBuffer`, `FuriMessageQueue`). Generate API design, driver integration, and ISR-safe usage tasks. | **450 rows** | ~2,600 tok | ~850 tok | 1.17M | 0.38M |
| **Bucket C: Radio Protocols & JS SDK (`mjs`)** | **15%** | Pair Sub-GHz protocol encoder/decoder `.c`/`.h` (94 protocols in `lib/subghz/protocols/`), NFC card parsers (`lib/nfc/`), IR codecs, `.js` scripts (`js_app/examples/`), and `documentation/` guides. | **270 rows** | ~2,800 tok | ~850 tok | 0.76M | 0.23M |
| **Total Dataset** | **100%** | **100% Ground-Truth Momentum Code (Zero Teacher-Invented C Code)** | **1,800 rows** | **~2,990 tok** | **~880 tok** | **~5.39M tok** | **~1.58M tok** |

> [!TIP]
> **Why the Teacher LLM Only Generates the Prompt + Explanation (and NEVER echoes the C code):**
> During distillation, we send the ground-truth Momentum code to the teacher LLM and ask it to output **only**:
> 1. `developer_prompt`: A realistic, detailed user prompt requesting that exact component/app.
> 2. `architectural_explanation`: A concise engineering breakdown of the Furi lifecycle, memory allocation, and HAL records used.
>
> Our local script (`export_chatml.py`) then programmatically stitches `developer_prompt` (as `user`) + `architectural_explanation` + the **exact, unmodified ground-truth Momentum code** (as `assistant`). This guarantees **0% hallucinated APIs**, prevents any teacher code truncation (`// ... rest of code`), and **cuts output token costs by ~75%**.

### 4.3 Estimated Teacher API Cost (for 1,800 Distilled Rows)

| Teacher Model Provider | Standard API Cost (5.39M In / 1.58M Out) | 50% Batch API Cost | Notes |
| :--- | ---: | ---: | :--- |
| **OpenAI `gpt-4o`** (\$2.50/1M in, \$10.00/1M out) | **\$29.28** | **\$14.64** | Fast, structured JSON schema adherence |
| **Anthropic `claude-sonnet-4-5`** (\$3.00/1M in, \$15.00/1M out) | **\$39.87** | **\$19.94** | Highest quality embedded C architectural reasoning |
| **OpenAI `gpt-4o-mini`** (\$0.15/1M in, \$0.60/1M out) | **\$1.76** | **\$0.88** | Ultra-low-cost option for rapid pipeline testing |

*(Total training token volume in the final stitched ChatML dataset—including the stitched ground-truth C code—will be **~7.8M tokens across 1,800 rows**, ideal for 3 epochs of QLoRA fine-tuning on `Qwen2.5-Coder-14B-Instruct` in ~2.5 hours on a single A100/H100 80GB or ~4.5 hours on an A100 40GB / RTX 4090).*

---

## 5. Step-by-Step Execution Checklist & Verification Gates

### Milestone 1: Environment Setup & Local Corpus Extraction
- [ ] **1.1** Initialize Python virtual environment and `pyproject.toml` (`ast`, `pydantic`, `httpx`, `fastmcp`, `rich`, `pyyaml`, `tiktoken`).
- [ ] **1.2** *(Optional - User Choice)* Initialize `Momentum-Firmware/applications/external` submodule (`Next-Flip/Momentum-Apps`) if you want the 90+ bundled Momentum external apps included locally.
- [ ] **1.3** Implement `src/data_pipeline/fam_parser.py` and `src/data_pipeline/audit_and_extract.py` enforcing the Momentum-first hierarchy, the OFW 15-file documentation diff, and the strict bloat filter (excluding `assets/`, `lib/u8g2/`, `lib/fatfs/`, `lib/cmsis_core/`, `lib/stm32wb_copro/`, `lib/FreeRTOS-Kernel/`, `site_scons/`, `scripts/`, and all binary/image extensions).
- [ ] **Verification Gate 1:** Run `pytest tests/test_fam_parser.py tests/test_bloat_filter.py` and inspect `data/raw_chunks/manifest_summary.json` to verify 0 excluded paths or binary files leaked into the chunks and bucket ratios match 60% / 25% / 15%.

### Milestone 2: Reverse-Prompt Distillation & Sanitization Pipeline
- [ ] **2.1** Implement `src/data_pipeline/chunker.py` to bundle `.fam` + `.c`/`.h` files into <= 6,000-token ground-truth units across Buckets A, B, and C (plus synthetic compiler-error repair pairs generated by mutating known API calls).
- [ ] **2.2** Implement `src/data_pipeline/reverse_distill.py` with async rate-limiting, checkpoint resumption, and structured JSON output (`developer_prompt`, `architectural_explanation`).
- [ ] **2.3** Implement `src/data_pipeline/sanitize_dataset.py` and `export_chatml.py` to strip any refusal/disclaimer phrasing, verify zero `// ...` or `/* TODO */` truncations in stitched code, and output ChatML JSONL (`data/final_jsonl/train.jsonl` and `val.jsonl`).
- [ ] **Verification Gate 2:** Run a 15-sample dry-run across Buckets A, B, and C, validate JSONL schema and token lengths (`<= 8192`), and run `pytest tests/test_sanitizer.py`.

### Milestone 3: QLoRA Training, 16-Bit Merge & Heretic Abliteration Scripts
- [ ] **3.1** Create `src/training/train_qlora_unsloth.py` and `configs/qlora_unsloth_config.yaml` (`Qwen/Qwen2.5-Coder-14B-Instruct` or `7B-Instruct`, 4-bit NF4, `max_seq_length=8192`, `r=32`, `lora_alpha=32`, all 7 linear layers, `train_on_responses_only`).
- [ ] **3.2** Create `src/training/merge_fp16.py` to fuse the trained LoRA adapter into standalone `bf16`/`fp16` `safetensors` weights (`./merged_flipper_fp16`).
- [ ] **3.3** Create `src/training/run_heretic.sh` and `configs/heretic_config.yaml` to run `heretic ./merged_flipper_fp16` after merging, using Optuna-guided directional ablation to remove refusal vectors while preserving coding perplexity (KL divergence guard).
- [ ] **3.4** Create `src/training/export_gguf.sh`, `configs/Modelfile.flipper-heretic`, and `configs/vllm_serve.yaml` for `Q4_K_M` / `Q5_K_M` GGUF export and local/cloud serving.
- [ ] **Verification Gate 3:** Validate training scripts via syntax/config dry-run and verify `Modelfile.flipper-heretic` chat template matches the exact ChatML system prompt and stop tokens used in `export_chatml.py`.

### Milestone 4: Scout Community Discovery Agent & SQLite FTS5 Index
- [ ] **4.1** Implement `src/harness/scout/local_catalog_index.py` (Tier 1) to index all Momentum `application.fam` manifests and `furi`/`furi_hal` headers into `data/catalog_index.sqlite`.
- [ ] **4.2** Implement `src/harness/scout/official_catalog_sync.py` (Tier 2) and `github_live_search.py` (Tier 3).
- [ ] **4.3** Implement `src/harness/scout/repo_digest.py` (`fetch_community_tool`) to shallow-clone into `.reference_cache/`, verify `.fam`/`.js` integrity, and output a structured `ScoutDigest` (`DIRECT_BUILD`, `FORK_AND_ADAPT`, or `REFERENCE_ONLY`).
- [ ] **Verification Gate 4:** Run `pytest tests/test_scout_index.py` and test live queries against the local index (e.g., `"subghz rolling code"`, `"esp32 uart"`, `"nfc mifare"`) to verify sub-10ms retrieval and accurate `ScoutDigest` scoring.

### Milestone 5: Heretic Builder Agent, `ufbt` Compiler Gate & MCP Server
- [ ] **5.1** Configure local `ufbt` against the Momentum SDK. *(Corrected 2026-10-28: the index is `https://up.momentum-fw.dev/firmware/directory.json`, not `/directory.json`. We pin the exact SDK zip for `d3f89dfe` via `configs/firmware_pin.yaml` instead of a moving channel.)*
- [ ] **5.2** Implement Builder tools in `src/harness/builder/`:
  - `search_momentum_headers` (instant FTS5 + regex lookup of exact function signatures and struct fields in `furi/` and `targets/f7/furi_hal/`).
  - `scaffold_and_write_app` (writes/updates `.fam`, `.c`, `.h` inside the active build directory).
  - `compile_with_ufbt` (runs `ufbt`, captures stdout/stderr, and parses GCC diagnostics into structured `file:line:col: error` objects with suggested header lookups).
  - `deploy_to_flipper_usb` (executes `ufbt launch` or copies the compiled `.fap` to `/ext/apps/<category>/` over USB serial).
- [ ] **5.3** Implement `src/harness/builder/self_healing_loop.py` and expose the unified toolset via `src/harness/mcp_server.py`.
- [ ] **Verification Gate 5 (End-to-End Integration Test):** Run an end-to-end test where the harness receives a prompt, executes **Scout Discovery -> Plan -> Scaffold/Write -> Compile with `ufbt` -> Self-Heal any simulated compiler error -> Produce a verified `.fap` binary**.

---

## 6. Open Decisions for Your Approval Before Phase 2

1. **Initialize `Momentum-Firmware/applications/external` Submodule?**
   - Should we run `git -C Momentum-Firmware submodule update --init --depth 1 applications/external` (`Next-Flip/Momentum-Apps`) so those ~90 extra Momentum-curated `.fap` apps are included in Tier 1 Scout indexing and Bucket A training?
2. **Teacher LLM Selection for Reverse-Prompt Distillation:**
   - Which API provider/model do you want configured as the default teacher (`claude-sonnet-4-5`, `gpt-4o`, or an OpenAI-compatible endpoint like DeepSeek/local)?
3. **Base Model Size for QLoRA Config:**
   - Should we default `configs/qlora_unsloth_config.yaml` to `Qwen/Qwen2.5-Coder-14B-Instruct` (with `7B-Instruct` as a toggleable profile), and what GPU VRAM target will you run training on (e.g., 24GB RTX 3090/4090 vs. 40GB/80GB A100/H100)?
