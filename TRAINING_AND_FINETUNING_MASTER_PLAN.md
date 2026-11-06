# FlipperDev AI: Master Engineering, Training & Fine-Tuning Execution Plan

**Use this file for the “why” and the acceptance gates.** Start with the [current execution map](#current-execution-map). Open [§4](#4-detailed-subsystem-specifications) for a subsystem's design, [§6](#6-minimum-viable-product-mvp-proposal) for the A/B/C/D experiment, and [§§7–9](#7-milestone-1-specification--verified-completion-report) for implementation records. Use the [short workflow](BUILD_WORKFLOW.md) for day-to-day work and the [implementation checklist](IMPLEMENTATION_PLAN.md#5-current-execution-checklist-and-verification-gates) for tickets. Sections 5–6 include estimates and proposed thresholds; verify costs and outcomes before making commitments.

<a id="current-execution-map-october-28-2026"></a>

## Current execution map

Status reconciled on **November 5, 2026** from the retained evidence linked below.
This map is the current status authority; dated sections and reports retain their
original scope. Recorded results are not fresh reruns of the current working tree,
and incomplete work does not imply a job or agent is currently running.

This document is the **source of truth for objectives, subsystem boundaries, and milestone names**. [`IMPLEMENTATION_PLAN.md`](IMPLEMENTATION_PLAN.md) is the ordered execution checklist; its earlier audit, architecture sketch, dataset estimates, and Scout proposal are background. [`MILESTONE_2_REVIEW.md`](MILESTONE_2_REVIEW.md) records the independently reproduced retrieval results and defects. A checked item in an implementation table means the feature exists; it does not override a failed acceptance gate.

| Milestone | Deliverable | Current status | Gate to advance |
| :--- | :--- | :--- | :--- |
| **1 — Pinned foundation** | Momentum-first corpus, OFW documentation backfills, `.fam` parser, pinned uFBT build | **Implemented; historical foundation checks passed**. [Recorded gates](IMPLEMENTATION_PLAN.md#milestone-1--pinned-foundation-complete) cover 2,619 records and a reference build | Reproduce required checks after pin/toolchain changes; provision SDK and checkouts separately |
| **2 — Firmware knowledge and RAG** | Structural chunks, symbol links, lexical/dense/hybrid retrieval, retrieval benchmark | **Implemented; original Gate 2 passed at `0e01c93`**. [Gate record](IMPLEMENTATION_PLAN.md#milestone-2--firmware-knowledge-and-rag-complete-gate-2-verified) preserves the 16-test result; later [diagnostics](docs/FLIPPERDEV.md#current-checkpoint-rag-diagnostics--october-30-2026) expose context-coverage limits | Keep fingerprints aligned and test SDK dependency coverage; retrieval scores alone do not establish coding effectiveness |
| **3 — Coding harness and development workflow** | Workbench, controller-owned builds, independent host behavior drivers, traces, optional specialist, browser Studio | **Implemented; bounded engineering validation recorded**. [Three live controller cases](docs/evidence/controller_workflow_20261104.json) passed SDK/host checks; [Studio validation](docs/AGENT_BUILD_WORKFLOW.md#local-browser-studio-2026-11-04) remains local/replayed | Verify current source and failure paths; exercise a fresh live Studio session before claiming that path live-tested; task-specific behavior and hardware remain separate |
| **4 — Base-model coding baseline** | Same unmodified model and frozen tasks without RAG (A) and with RAG (B) | **Runner and historical scorecard exist; effectiveness unproven**. The [M4 scorecard](data/evaluation/milestone4_ab_scorecard.json) is a diagnostic baseline, not a completed controlled comparison for the tuned checkpoint | Reconcile trace/protocol provenance, use fresh confirmatory families with retrieval/training exclusions, and record independent functional verdicts under identical budgets |
| **5 — Verified data** | Resumable generation/review, pinned builds, family splits, deterministic export | **Pipeline and selected dataset exist; 1,800 target incomplete**. [Progress](data/luna_dataset_1800/progress.json) records **570 accepted rows: 381 train / 98 validation / 91 test**, 520 unique answers, and 1,230 remaining | Preserve selected release/reviewer provenance and quarantine; confirm evaluation exclusions; distinguish row count from independent programs and device coverage |
| **6 — Tuning and controlled comparison** | Recorded training checkpoint and base/RAG/adapter/adapter-plus-RAG comparison | **One-epoch managed LoRA control succeeded; improvement unproven**. [Training record](data/google_cloud_tuning/oom_diagnostic_results.md) uses 381/98 rows; [eight-task diagnostics](evidence/four_pillars_20261030_scaffold_v2/comparison_v1_v2.json) do not complete the [four-arm comparison](data/synthetic_pilot_v1/comparison_plan.json) | Freeze model/data/index identities, tasks and scoring; compare A/B/C/D with uncertainty before claiming training benefit or deciding on further training |
| **7 — Scale and optional ablations** | Larger dataset, reranker, model/adapter ablations, optional Configuration E | **Partial dataset expansion recorded; further quality gains unproven**. The directory name `luna_dataset_1800` is a target, not a completed release | Base further scaling/ablations on the controlled comparison; retain each treatment's own evidence |
| **8 — Optional inference-agent expansion** | Multiple cooperating agents inside the finished product | **Deferred** | Add only if the single-agent evaluation reveals a specific bottleneck |

Multiple **development** agents may implement and independently verify separate workstreams using isolated worktrees and a shared acceptance checklist. This does not change the initial **single-agent inference harness** in Milestone 3.

For current development, use the [working checklist](BUILD_WORKFLOW.md): validate
the local tooling, then close the outstanding evidence gates above. Dataset
generation and tuning have already occurred; their existence does not satisfy
the original effectiveness gate. Additional training is not a prerequisite for
using the local workbench, and local development checks do not certify a model.

The retained reports include historical host paths and hashes. Some raw captures,
intermediate exports, SDK caches and binaries were pruned or kept local; consult
each report and the [dataset retention notes](data/luna_dataset_1800/README.md#git-checkpoints)
before promising replay. FlipperDev targets pinned Momentum. The independently
installed [hardware verifier](docs/HARDWARE.md) uses its separate Official SDK
profile; its device acceptance cannot be inferred from these development results.

> [!IMPORTANT]
> **Scope of this document:** The sections below preserve the architectural specification, data verification design, fine-tuning method, and earlier milestone evidence. Use the execution map above for current status.
> - **Firmware Target:** Non-official firmware ([`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware) at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`) serves as the primary authoritative source of truth, supplemented by 15 missing developer documentation/test files from [`flipperzero-firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware) (commit `66613d2b46e4aa533aeaf8181d2a1e6566616a4e`).
> - **Cross-Reference Scope:** This plan references [`IMPLEMENTATION_PLAN.md`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md) strictly where its repository audit findings (§1), data/training directory layout (§2), ground-truth dataset buckets (§4), and `ufbt` compiler/header verification interfaces (§3.1, §5.2) intersect with knowledge indexing, teacher data generation, model training, evaluation, and the single-agent harness.

---

## 1. Project Interpretation & Core Technical Hypothesis

### 1.1 Mission & Scope
**FlipperDev AI** is not a conversational wrapper around a general-purpose LLM. It is an evaluation-driven, closed-loop machine learning and embedded software engineering system designed to author, verify, debug, and maintain native C applications (`.fap` external applications) and JavaScript (`mjs`) plugins for the Flipper Zero running **Momentum Firmware** (`STM32WB55RG` Cortex-M4, Furi OS, `furi_hal`).

Off-the-shelf foundation models fail systematically on Flipper Zero development due to:
1. **API Drift & Deprecation:** Models trained on public GitHub scrapes conflate legacy 2022–2023 Official Firmware (OFW) APIs (e.g., removed `ValueMutex`, legacy `furi_hal_uart_init` signatures, outdated `SubGhzEnvironment` calls) with current Momentum Firmware APIs.
2. **Resource Lifecycle & Memory Leaks:** Flipper applications execute in a constrained SRAM environment (256 KB total SRAM shared with the OS stack) where every `furi_record_open(...)`, `view_dispatcher_alloc()`, `gui_add_view_port()`, and `stream_alloc()` requires exact symmetrical teardown on exit.
3. **Unverified Multi-Turn Tool Calling:** General models frequently hallucinate header names, invent struct members, or fail to translate `arm-none-eabi-gcc` diagnostics from `ufbt` (micro Flipper Build Tool) into targeted header lookups and repairs.

### 1.2 Central Technical Hypothesis
We hypothesize that a **7B–14B open-weight coding model**, when trained via **QLoRA Supervised Fine-Tuning (SFT)** on a **compiler-verified, provenance-pinned dataset** derived from [`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware) and paired with a **version-pinned hybrid RAG system and single-agent `ufbt` verification harness**, will measurably outperform:
- The unmodified base model without RAG (**Configuration A**),
- The unmodified base model with RAG (**Configuration B**), and
- The fine-tuned model operating without RAG (**Configuration C**)

across **first-attempt `ufbt` build rate**, **multi-turn self-healing compile success rate**, **zero API hallucination rate**, and **static resource-lifecycle compliance**.

### 1.3 Locked Engineering Constraints (Confirmed)
1. **Firmware Source of Truth:** Strictly local [`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware) (`d3f89dfe2ef6b01839201598e9be1590cba80322`) + the 15 missing developer documentation/test files from [`flipperzero-firmware/documentation/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware/documentation) (`66613d2b46e4aa533aeaf8181d2a1e6566616a4e`). The uninitialized `applications/external` submodule is excluded to preserve a clean, authoritative core Momentum corpus.
2. **Zero-API-Cost Teacher Strategy (Leveraging Existing Subscriptions):** Synthetic dataset generation will leverage your existing **Gemini Pro / Antigravity IDE subscription** and **ChatGPT Plus subscription** via a structured **Batch-Packet & Google AI Studio Free-Tier Hybrid Workflow** (saving 100% of external Teacher API costs while strictly respecting provider Terms of Service—no brittle browser scraping).
3. **Cloud Compute Budget Cap:** Hard ceiling of **\$100.00 in Microsoft Azure credits**, now dedicated **100% to GPU VM training, post-training ablation, and high-throughput `vLLM` evaluation** (~9.5 hours on an A100 80GB On-Demand or 35+ hours on Spot, leaving a >\$55 safety buffer).
4. **Controlled Directional Ablation (`heretic-llm`):** Directional ablation (`run_heretic.sh`) is strictly isolated from the Milestone 6 QLoRA SFT experiment. We will evaluate the clean QLoRA SFT model across the full 2×2 benchmark (**Configs A–D**) first, and then execute `heretic-llm` as **Configuration E (Post-SFT Abliterated + RAG)** using the exact same held-out evaluation benchmark to verify zero degradation in compilation accuracy.

---

## 2. Architectural Decomposition (The Six Subsystems)

```mermaid
flowchart TB
    subgraph S1["Subsystem A: Version-Pinned Knowledge & Hybrid RAG"]
        Repo["Momentum-Firmware (d3f89dfe)<br/>+ 15 OFW Doc Files (66613d2b)"] --> Parser["Tree-Sitter C Parser + AST .fam Parser<br/>(src/data_pipeline/audit_and_extract.py)"]
        Parser --> Index["Hybrid Index: SQLite FTS5 (BM25/Symbol)<br/>+ Dense Vector Embeddings + Metadata Store"]
    end

    subgraph S2["Subsystem B: Teacher Synthetic Data & Verification Pipeline"]
        Curr["Stage A/B: Curriculum & Feasibility Filter"] --> Teacher["Stage C: Teacher LLM + Ground-Truth Reverse Distillation"]
        Index --> Teacher
        Teacher --> Verifier["Stage D/E: Independent Verifier<br/>(ufbt Build + Static Analysis + Reviewer)"]
        Verifier --> Curate["Stage F: Curated SFT Dataset<br/>(6 Categories, Family-Split, Contamination-Free)"]
    end

    subgraph S3["Subsystem C: Reproducible Fine-Tuning Pipeline"]
        Curate --> Pilot["Pilot SFT (150-300 rows)<br/>Validate Chat Template & Assistant Loss Mask"]
        Pilot --> FullSFT["Full QLoRA SFT (1,800+ rows)<br/>Qwen2.5-Coder-7B/14B (NF4, r=32, alpha=32)"]
        FullSFT --> Merge["FP16 Merge & Post-Processing<br/>(src/training/merge_fp16.py)"]
    end

    subgraph S4["Subsystem D: Modular Single-Agent Harness"]
        Merge --> Agent["Single-Agent Execution Loop<br/>(Base or Fine-Tuned Model Adapter)"]
        Index <--> Agent
        Agent <--> Tools["Authorized Tool Sandbox<br/>(Read/Edit Workspace, Header/Doc RAG, ufbt Build, Static Check)"]
    end

    subgraph S5["Subsystem E: Evaluation & Ablation Framework"]
        Agent --> Eval["2x2 Factorial Matrix (Configs A, B, C, D)<br/>Held-Out Task Families + Ablation Suite"]
    end

    subgraph S6["Subsystem F: Continuous Improvement Loop"]
        Eval --> Telemetry["Execution Trace & Failure Classifier"]
        Telemetry -->|"Recurring Failure Patterns"| Curr
    end
```

### Subsystem Responsibilities & Interfaces

| Subsystem | Core Responsibility | Inputs | Outputs | Mapping to [`IMPLEMENTATION_PLAN.md`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md) |
| :--- | :--- | :--- | :--- | :--- |
| **A. Knowledge Acquisition & Hybrid RAG** | Parse, chunk, and index version-pinned `Momentum-Firmware` C/H symbols, `.fam` manifests, and docs; evaluate retrieval independently of the LLM. | Raw files in [`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware) & [`flipperzero-firmware/documentation/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware/documentation). | Version-pinned symbol & chunk index (`data/catalog_index.sqlite` + vector store) with provenance metadata. | Reuses the repository audit & bloat filter ([`IMPLEMENTATION_PLAN.md#L18-L56`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L18-L56)) and extends `local_catalog_index.py` & `header_search.py` ([`#L95-L100`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L95-L100)). |
| **B. Teacher Synthetic Data Pipeline** | Generate feasible tasks, combine reverse-distilled ground-truth Momentum apps with multi-turn tool/repair trajectories, and verify every candidate via `ufbt` and static checks. | Indexed knowledge base, curriculum specifications, Teacher API. | Verified, deduplicated, family-split ChatML training records (`data/final_jsonl/train.jsonl`). | Expands `src/data_pipeline/` ([`IMPLEMENTATION_PLAN.md#L76-L83`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L76-L83)) and the 60/25/15 bucket strategy ([`#L196-L212`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L196-L212)) into a 6-stage verified pipeline. |
| **C. Fine-Tuning Pipeline** | Execute reproducible QLoRA SFT with strict assistant-only loss masking, track experiment telemetry, and gate checkpoints on held-out metrics. | Curated `train.jsonl` / `val.jsonl`, base model weights, training config YAML. | Versioned LoRA adapters, merged FP16 checkpoints, GGUF exports, and training telemetry logs. | Refines `src/training/` and `configs/qlora_unsloth_config.yaml` ([`IMPLEMENTATION_PLAN.md#L71-L88`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L71-L88), [`#L240-L245`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L240-L245)). |
| **D. Custom Agent Harness** | Provider-agnostic single-agent loop managing state, schema-validated tool execution, workspace sandboxing, and `ufbt` compilation feedback. | Task specification, model endpoint (base or fine-tuned), isolated workspace. | Verified `.fap` binary, structured execution state trace, and grounded final report. | Consolidates `src/harness/builder/` ([`IMPLEMENTATION_PLAN.md#L99-L105`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L99-L105)) into a strict single-agent harness first, deferring multi-agent orchestration until proven necessary. |
| **E. Evaluation & Experimental Design** | Run controlled benchmarks across Configurations A, B, C, and D plus component ablations on held-out task families. | Held-out evaluation benchmark, agent harness, model configurations. | Quantitative scorecards (build rate, repair iterations, hallucination rate, latency, cost). | New dedicated subsystem (`src/evaluation/`) required before full-scale training. |
| **F. Continuous Improvement Pipeline** | Log production/evaluation traces, classify failure modes, and synthesize targeted training data for subsequent adapter iterations. | Agent execution traces, compiler failures, static analysis defects. | Failure taxonomy reports, targeted delta datasets, and regression-gated adapter upgrades. | New dedicated subsystem (`src/continuous_improvement/`) closing the loop between harness and dataset curation. |

---

## 3. Research Findings & Verified Baseline Facts vs. Assumptions

Following the principle of **Evidence Before Assumptions**, below is what has been directly verified in the local workspace versus what remains to be benchmarked or decided:

### 3.1 Verified Workspace & Firmware Facts
1. **Pinned Non-Official Firmware Commit (`Momentum-Firmware`):**
   - Path: [`/Users/nealdamireddy/Documents/ChatGPT/flipper zero/Momentum-Firmware`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware)
   - Git Commit SHA: `d3f89dfe2ef6b01839201598e9be1590cba80322`
   - License: `GPL-3.0` (verified across firmware headers and root repository).
   - Contains **91 `application.fam` manifests** defining **257 `App()` targets**, **857 `.c` files** and **460 `.h` files** in `applications/`, **60 core OS/HAL headers** (`furi/` and `targets/f7/furi_hal/`), and **606 radio/protocol/toolbox `.c`/`.h` files** (`lib/subghz/`, `lib/nfc/`, `lib/infrared/`, `lib/toolbox/`).
   - Detailed file counts and directory weights are cataloged in [`IMPLEMENTATION_PLAN.md` (§1.2, lines 16–42)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L16-L42).
2. **Supplementary Official Firmware Commit (`flipperzero-firmware`):**
   - Path: [`/Users/nealdamireddy/Documents/ChatGPT/flipper zero/flipperzero-firmware`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/flipperzero-firmware)
   - Git Commit SHA: `66613d2b46e4aa533aeaf8181d2a1e6566616a4e`
   - As documented in [`IMPLEMENTATION_PLAN.md` (§1.3, lines 52–55)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L52-L55), `applications/examples/` is byte-for-byte identical to Momentum, while `flipperzero-firmware/documentation/` provides **15 markdown files** (4 app development tutorials and 11 hardware test specs) that were removed in Momentum.
3. **Identified Repository Bloat (Must Be Excluded from Indexing & Training):**
   - As verified in [`IMPLEMENTATION_PLAN.md` (§1.3, lines 45–47)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L45-L47), `lib/u8g2/` contains **29.73 MB** of C byte-array font tables, and `lib/fatfs/` contains **2.13 MB** of generic FAT filesystem driver code. Excluding `assets/`, `lib/u8g2/`, `lib/fatfs/`, `lib/cmsis_core/`, `lib/stm32wb_copro/`, `lib/FreeRTOS-Kernel/`, `site_scons/`, and `scripts/` reduces the corpus to **11.71 MB of high-signal Momentum C/H/JS/MD source**.
4. **Uninitialized External Apps Submodule:**
   - [`Momentum-Firmware/.gitmodules`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware/.gitmodules#L1-L3) points `applications/external` to `https://github.com/Next-Flip/Momentum-Apps.git`, which currently has 0 local files until initialized.

### 3.2 Engineering Assumptions to Validate Empirically
- **Assumption 1 (Retrieval Complexity):** We do *not* assume a graph database (e.g., Neo4j) is needed. Because C header inclusions (`#include`), struct definitions, and `furi_record_open` identifiers follow strict naming conventions (`furi_hal_*`, `view_dispatcher_*`), we hypothesize that **SQLite FTS5 (BM25 + exact symbol index) + Dense Embeddings + Cross-Encoder Reranking** will achieve `Recall@5 >= 0.90` without the operational overhead of a knowledge graph.
- **Assumption 2 (Single-Agent Sufficiency):** While [`IMPLEMENTATION_PLAN.md` (§3)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L122-L151) sketched a two-agent "Scout + Builder" flow, our engineering philosophy dictates starting with a **single-agent harness** equipped with modular retrieval and build tools. Multi-agent routing (e.g., separate Scout, Planner, or Reviewer agents at inference time) will only be introduced in Milestone 8 if single-agent evaluation demonstrates context-window bottlenecks.
- **Assumption 3 (Dataset Scaling):** We do *not* assume 1,800 synthetic examples will automatically improve performance over 300 verified examples. We will validate the pipeline with a **300-row Pilot Dataset** first, measure learning curves against held-out tasks, and scale to the full 1,800-row target ([`IMPLEMENTATION_PLAN.md` §4.2](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L196-L205)) only after confirming positive transfer and zero formatting/masking bugs.

---

## 4. Detailed Subsystem Specifications

### 4.1 Subsystem A: Specialized Knowledge Acquisition & Hybrid RAG

#### 1. Ingestion & Syntax-Aware Parsing (`src/data_pipeline/audit_and_extract.py`, `src/harness/rag/indexer.py`)
- **Tree-Sitter C Parsing:** Rather than naive character-count chunking that splits C structs or functions mid-body, use `tree-sitter-c` to parse `.h` and `.c` files into AST nodes:
  - `function_definition` and `declaration` (function prototypes)
  - `struct_specifier`, `enum_specifier`, and `type_definition` (`typedef`)
  - `preproc_def` (`#define` constants/macros) and `preproc_include` (`#include` graph)
  - Preceding Doxygen comment blocks (`/** ... */`) attached directly to the symbol they document.
- **AST Manifest Parsing (`src/data_pipeline/fam_parser.py`):** As specified in [`IMPLEMENTATION_PLAN.md` (§3.1, line 154)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L154), parse `application.fam` files via Python's `ast.parse()` to extract `appid`, `apptype`, `entry_point`, `requires`, `fap_Category`, `fap_libs`, and `sources`.

#### 2. Required Metadata Schema per Indexed Item
Every indexed chunk or symbol record stored in SQLite/Parquet must preserve:
```json
{
  "chunk_id": "momentum_d3f89dfe_furi_hal_subghz_h_004",
  "source_repo": "Momentum-Firmware",
  "source_path": "targets/f7/furi_hal/furi_hal_subghz.h",
  "git_commit": "d3f89dfe2ef6b01839201598e9be1590cba80322",
  "firmware_flavor": "Momentum",
  "source_type": "api_header",
  "language": "c",
  "api_symbols": ["furi_hal_subghz_reset", "furi_hal_subghz_load_custom_preset", "FuriHalSubGhzPreset"],
  "includes_dependencies": ["stdbool.h", "stdint.h", "furi_hal_gpio.h"],
  "furi_records": [],
  "license": "GPL-3.0",
  "validation_status": "authoritative_head",
  "ingested_at": "2026-10-28T16:42:00Z",
  "declaration_ref": "targets/f7/furi_hal/furi_hal_subghz.h:L42-L68",
  "implementation_ref": "targets/f7/furi_hal/furi_hal_subghz.c:L115-L164",
  "usage_example_refs": ["applications/main/subghz/subghz_cli.c:L88"]
}
```

#### 3. Retrieval Architecture & Progressive Investigation
We will implement and benchmark four progressive retrieval tiers within `src/harness/rag/`:
1. **Lexical + Exact Symbol Retrieval:** SQLite FTS5 (`BM25`) + exact symbol lookup table on `api_symbols` and `appid`.
2. **Dense Vector Retrieval:** Local code embeddings (`BAAI/bge-large-en-v1.5` or `jinaai/jina-embeddings-v2-base-code`) over AST-segmented chunks + Doxygen summaries.
3. **Hybrid Retrieval (Reciprocal Rank Fusion - RRF):** Combines exact symbol match boost + BM25 lexical rank + dense vector cosine similarity, filtered by metadata (`firmware_flavor == "Momentum"`, `source_type`).
4. **Cross-Encoder Reranking & Context Budgeting:** Top-25 hybrid candidates are reranked via `BAAI/bge-reranker-v2-m3` down to Top-$K$, then assembled by a **Context Assembler** that enforces a strict token budget (e.g., $\le 3,000$ tokens) while automatically pulling in referenced struct definitions if a retrieved function signature uses an opaque typedef.

#### 4. Independent RAG Evaluation Benchmark (`src/flipperdev/rag/benchmark.py`)
The current Milestone 2 benchmark has **50 development queries and 10 held-out queries**. A 100-query benchmark with nDCG and the reranker described above is a later expansion, not evidence already delivered by Milestone 2. Correct the present benchmark's labels and scorer before using either benchmark to choose a model. The expanded benchmark would track:
- **Metrics Tracked:**
  - `Recall@K` ($K \in \{1, 3, 5, 10\}$)
  - `MRR@10` (Mean Reciprocal Rank) and `nDCG@10`
  - **Exact Symbol Hit Rate:** Percentage of queries naming a specific `furi_*` or `furi_hal_*` symbol or struct where the exact declaration header appears in Top-3.
  - **Firmware-Version Purity:** Percentage of retrieved chunks pinned to `Momentum-Firmware` (`d3f89dfe`) vs. obsolete/contradictory APIs (Target: `100%`).
  - **P95 Retrieval Latency:** Target `< 50 ms` for lexical+vector hybrid, `< 250 ms` with reranking.

---

### 4.2 Subsystem B: Teacher-Model Synthetic Data & Verification Pipeline

To satisfy both the **Zero-Hallucination Ground-Truth Reverse Distillation** design in [`IMPLEMENTATION_PLAN.md` (§4.2, lines 206–212)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L206-L212) and the **Multi-Stage Verified Trajectory** requirements of the Master Prompt (§3), our synthetic pipeline operates in six explicit stages:

```mermaid
flowchart LR
    A["Stage A: Curriculum Generator<br/>(11 Task Families, Controlled Difficulty)"] --> B["Stage B: Feasibility Gate<br/>(External .fap vs Core FW Check)"]
    B --> C["Stage C: Grounded Solution & Reverse Distillation<br/>(Teacher + Momentum RAG + ufbt Sandbox)"]
    C --> D["Stage D: Independent Verifier<br/>(ufbt Build + cppcheck + Resource Audit)"]
    D --> E["Stage E: Technical Reviewer<br/>(Advisory Defect & Spec Compliance Audit)"]
    E --> F["Stage F: Dataset Curator<br/>(6 Categories, Deduplication, Family Split)"]
```

#### Stage A: Curriculum Generation (`src/data_pipeline/curriculum.py`)
Tasks are organized into **11 core capability families** across 3 difficulty levels (`L1: Foundational`, `L2: Subsystem Integration`, `L3: Multi-Scene & Hardware Protocol`), adhering strictly to authorized development, hardware testing, and educational diagnostics (excluding unauthorized access, credential harvesting, or jamming):
1. Basic `.fap` application skeleton & `application.fam` configuration
2. Canvas GUI rendering, custom drawing callbacks, and fonts/icons
3. Input event queues (`FuriMessageQueue`), short/long/repeat key handling
4. Application state structs, mutexes (`FuriMutex`), and thread-safe state updates
5. Multi-view navigation (`ViewDispatcher`, `SceneManager`, `Submenu`, `Widget`, `TextInput`, `DialogEx`)
6. SD card Storage API (`RECORD_STORAGE`, `FlipperFormat` key-value file read/write)
7. Deterministic resource allocation and teardown (`_alloc` / `_free` symmetry, record closing)
8. GPIO pin configuration, PWM, I2C/SPI sensor polling, and UART framing
9. Authorised Sub-GHz / NFC / Infrared protocol parsing and signal diagnostics (`lib/subghz`, `lib/nfc`, `lib/infrared`)
10. Compiler-error diagnosis and repair (mutated signatures, missing `#include`, incompatible pointer types)
11. Multi-subsystem integration (e.g., GPIO/UART sensor reader with SceneManager UI and SD card logging)

Each task specification JSON includes: `task_id`, `family_id`, `difficulty`, `target_firmware_commit` (`d3f89dfe`), `natural_language_prompt`, `functional_requirements`, `constraints`, `acceptance_criteria`, and `verification_method`.

#### Stage B: Feasibility Assessment (`src/data_pipeline/feasibility_gate.py`)
Before invoking solution generation, an automated feasibility check verifies:
- Can this task be compiled as a standalone external `.fap` (`FlipperAppType.EXTERNAL`) using public `furi` and `furi_hal` symbols exported in the Momentum SDK (`f7-firmware-C` API symbols table)?
- Does it assume non-existent hardware (e.g., built-in Wi-Fi without an external UART/SPI module) or require modifying internal RTOS kernel files not exposed to `.fap` plugins?
- Infeasible or ambiguous specifications are rejected or revised before spending teacher tokens.

#### Stage C: Dual-Path Grounded Solution Generation (`src/data_pipeline/reverse_distill.py` & `trajectory_generator.py`)
We combine two complementary grounded generation modes:
1. **Path 1 — Ground-Truth Reverse Distillation (Anchor Examples):**
   - As detailed in [`IMPLEMENTATION_PLAN.md` (§4.2, lines 196–212)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L196-L212), we take verified, unmodified Momentum source bundles across **Bucket A (60% Native C Apps)**, **Bucket B (25% Furi/HAL Headers & Drivers)**, and **Bucket C (15% Radio Protocols & JS SDK)**.
   - The Teacher LLM receives the ground-truth code and generates the realistic `developer_prompt` and grounded `architectural_explanation`, while `export_chatml.py` stitches the exact ground-truth Momentum C code into the assistant response.
2. **Path 2 — Grounded Multi-Turn Tool & Repair Trajectories:**
   - For novel curriculum tasks and compiler-error repair tasks, the Teacher LLM operates inside the controlled sandbox (`src/harness/`) with access to `search_momentum_headers`, `search_firmware_docs`, `scaffold_and_write_app`, and `compile_with_ufbt`.
   - Every tool call, retrieved chunk ID, file diff, and actual `ufbt` compiler output is recorded verbatim. **Zero tool observations or compiler outputs are ever fabricated.**

#### Stage D: Independent Verification Pipeline (`src/data_pipeline/verifier.py`)
Every candidate solution (whether from Path 1 or Path 2) undergoes automated, tool-driven verification independent of the teacher model:
1. **Structural & Manifest Check:** Valid `application.fam` parsed via `fam_parser.py`; all referenced `sources` and `fap_icon` paths exist.
2. **Pinned `ufbt` Compilation Gate:** Executed against the Momentum SDK (`ufbt` in isolated temp workspace) with `-Wall -Wextra -Werror`. Must exit with return code `0` and produce a valid `.fap` ELF binary.
3. **Static Analysis & Resource-Lifecycle Audit:**
   - Runs `cppcheck --enable=warning,performance,portability --error-exitcode=1`.
   - Runs a custom AST **Furi Resource Lifecycle Auditor** (`src/data_pipeline/resource_auditor.py`) that verifies deterministic pairing of:
     - `furi_record_open(RECORD_*)` $\leftrightarrow$ `furi_record_close(RECORD_*)`
     - `view_dispatcher_alloc()` $\leftrightarrow$ `view_dispatcher_free()`
     - `view_port_alloc()` $\leftrightarrow$ `view_port_free()`
     - `furi_message_queue_alloc()` $\leftrightarrow$ `furi_message_queue_free()`
     - `furi_mutex_alloc()` $\leftrightarrow$ `furi_mutex_free()`
     - `furi_stream_buffer_alloc()` $\leftrightarrow$ `furi_stream_buffer_free()`
4. **Automated Behavioral / Unit Tests:** Where pure logic/parsers are involved, executes host-side or firmware test suites.
5. **Explicit Verification Level Tagging:** Every record is tagged with its highest achieved verification tier:
   - `LEVEL_1_SOURCE_GROUNDED` (Header/doc reasoning verified against exact AST symbols)
   - `LEVEL_2_BUILD_VERIFIED` (Compiles cleanly into `.fap` via `ufbt` + passes `cppcheck` & AST resource audit)
   - `LEVEL_3_TEST_VERIFIED` (Passes automated behavioral/unit test assertions)
   - `LEVEL_4_DEVICE_VERIFIED` (Validated via USB hardware-in-the-loop deployment when Flipper hardware is connected)

#### Stage E: Separate Technical Reviewer (`src/data_pipeline/technical_reviewer.py`)
A separate reviewer prompt/process inspects the task requirements, final C code, retrieved header definitions, and `ufbt`/`cppcheck` logs to flag subtle logic bugs (e.g., blocking the GUI callback thread with `furi_delay_ms()`, stack overflow risks on the 4 KB app stack, missing input event consumption). Reviewer findings are stored as advisory metadata; any candidate flagged for severe defects (e.g., blocking inside a `ViewDrawCallback`) is rejected or routed for repair.

#### Stage F: Dataset Curation & Six Training Categories (`src/data_pipeline/curate_dataset.py`)
Accepted records are curated into six structured dataset subsets:
1. **`instruct_to_solution`:** Direct specification + retrieved context $\rightarrow$ architectural plan + complete `.fam`/`.c`/`.h` implementation.
2. **`tool_trajectories`:** Multi-turn agent trajectories demonstrating targeted header retrieval, file creation, and `ufbt` verification (pruned of redundant/failed search loops).
3. **`compiler_error_repair`:** Real `arm-none-eabi-gcc` error output from `ufbt` + broken source $\rightarrow$ header lookup + minimal corrective patch that compiles cleanly.
4. **`rag_api_reasoning`:** Deep Q&A and driver design grounded in `furi/` and `targets/f7/furi_hal/` headers (Bucket B).
5. **`architecture_and_design`:** Multi-scene `SceneManager` / `ViewDispatcher` state machine design and memory budget planning.
6. **`preference_pairs` (Reserved for Phase 2 DPO):** Paired `(chosen, rejected)` trajectories where `chosen` compiles on attempt 1 with clean resource teardown and `rejected` exhibits real compiler errors or resource leaks.

**Contamination & Deduplication Guards:**
- MinHash / AST structural deduplication ensures near-identical apps are filtered out.
- **Strict Task-Family & App-Directory Split:** Entire Momentum application directories (e.g., selected apps in `applications/main/` and `applications/examples/`) and entire synthetic task families are held out exclusively for the Evaluation Benchmark (§4.5) so zero code or near-identical variants leak into `train.jsonl`.

---

### 4.3 Subsystem C: Reproducible Fine-Tuning Pipeline

#### 1. Foundation-Model Selection Framework
Rather than picking a model arbitrarily, we compare our top open-weight coding candidates across concrete engineering criteria:

| Evaluation Criterion | `Qwen/Qwen2.5-Coder-7B-Instruct` | `Qwen/Qwen2.5-Coder-14B-Instruct` | `deepseek-ai/DeepSeek-Coder-V2-Lite-Instruct` (16B MoE / 2.4B Active) |
| :--- | :--- | :--- | :--- |
| **Embedded C & Pointer/Struct Accuracy** | High (strong C99/C11 pretraining) | **Very High** (near-32B fidelity on complex C structs/callbacks) | Medium-High (strong syntax, occasionally weaker on niche embedded HALs) |
| **Native Tool-Calling Reliability** | High (native Qwen2.5 `<tool_call>` ChatML tags) | **Very High** (robust multi-turn JSON schema adherence) | Medium (requires more custom template adaptation) |
| **Context Window Support** | 32K–128K (8,192 tokens used for SFT) | 32K–128K (8,192 tokens used for SFT) | 128K |
| **License** | Apache-2.0 (permissive commercial/research) | Apache-2.0 (permissive commercial/research) | DeepSeek License (permissive with use restrictions) |
| **QLoRA (NF4, seq=8192) VRAM Requirement** | **~12–16 GB VRAM** (Fits on RTX 4080/4090, L4, A10G) | **~22–28 GB VRAM** (Fits on RTX 3090/4090 24GB with Unsloth gradient checkpointing, or A100 40GB/80GB) | ~18–24 GB VRAM (MoE routing adds PEFT complexity) |
| **Local Inference Speed (Q4_K_M / Apple Silicon or GPU)** | ~45–70 tok/s | ~25–45 tok/s | ~55–80 tok/s |
| **Role in FlipperDev AI** | **Fast Pilot & 16GB VRAM Baseline** | **Primary Production Target (per [`IMPLEMENTATION_PLAN.md` §4.2](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L222))** | Secondary benchmark comparison only |

> [!NOTE]
> **Baseline First:** Before training, both `Qwen2.5-Coder-7B-Instruct` and `Qwen2.5-Coder-14B-Instruct` will be evaluated unmodified on the Milestone 4 benchmark (**Configurations A and B**) to establish quantitative baseline metrics.

#### 2. Training Architecture & Hyperparameter Specification (`configs/qlora_unsloth_config.yaml`)
We begin strictly with **Supervised Fine-Tuning (SFT)** using **QLoRA (4-bit NormalFloat `nf4` with double quantization)** via Hugging Face `TRL` (`SFTTrainer`), `PEFT`, `Accelerate`, and `Unsloth` (with standard `bitsandbytes` + FlashAttention-2 fallback for multi-GPU reproducibility):
- **Quantization:** 4-bit `nf4`, `bnb_4bit_compute_dtype = bfloat16`, `bnb_4bit_use_double_quant = True`.
- **LoRA Target Modules:** All 7 linear projection layers (`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`).
- **LoRA Rank & Alpha:**
  - Primary baseline config (matching [`IMPLEMENTATION_PLAN.md` §2, line 71](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L71)): `r = 32`, `lora_alpha = 32`, `lora_dropout = 0.0` (enables Unsloth fast kernels; `0.05` tested in ablation).
  - Controlled ablation grid: `r ∈ {16, 32, 64}` with `alpha / r ∈ {1.0, 2.0}`.
- **Sequence Length & Packing:** `max_seq_length = 8192` (sufficient for multi-file `.fam` + `.c` + `.h` + retrieved header context without truncation; packing disabled initially to preserve exact trajectory boundaries).
- **Optimization & Schedule:**
  - Optimizer: `adamw_8bit` (`weight_decay = 0.01`, `max_grad_norm = 1.0`)
  - Learning Rate: `2e-4` (for 7B) / `1.5e-4` (for 14B) with `cosine` scheduler and `warmup_ratio = 0.05`.
  - Effective Batch Size: `16` (`per_device_train_batch_size = 2`, `gradient_accumulation_steps = 8`).
  - Epochs: `3` epochs (evaluated at every `0.5` epoch checkpoint against validation loss and held-out `ufbt` build tasks).

#### 3. Strict Chat Template & Assistant-Only Loss Masking
- **ChatML Formatting (`<|im_start|>...<|im_end|>`):** Training records use the exact native `Qwen2.5-Coder-Instruct` chat and tool-call template.
- **Assistant-Only Loss Masking (`DataCollatorForCompletionOnlyLM` / `train_on_responses_only`):**
  - Loss is computed **exclusively** on `<|im_start|>assistant\n...<|im_end|>` tokens (model reasoning, `<tool_call>` invocations, and generated code).
  - All `<|im_start|>system`, `<|im_start|>user`, and `<|im_start|>tool` (compiler outputs, retrieved RAG headers, file contents) tokens are masked with `-100`.
  - **Why this is critical:** This guarantees the model is **never** trained to predict or fabricate tool responses, compiler outputs, or user instructions.

#### 4. Two-Phase Training Data Strategy (Pilot $\rightarrow$ Full Scale)
1. **Phase 1 — Pilot Dataset (300 Verified Rows):**
   - Balanced across Bucket A (180 rows), Bucket B (75 rows), and Bucket C (45 rows), including 50 multi-turn tool/repair trajectories.
   - Used to verify: loss masking accuracy (confirming non-assistant tokens have gradient `0`), chat template token alignment, adapter checkpoint saving/loading (`merge_fp16.py`), and baseline evaluation lift.
2. **Phase 2 — Full Curated Dataset (1,800 Verified Rows):**
   - Scaled to the full 1,800-row target specified in [`IMPLEMENTATION_PLAN.md` (§4.2, lines 199–205)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L199-L205) (`~7.8M` stitched tokens) only after Phase 1 passes verification.
3. **Optional Post-Merge Directional Ablation (`run_heretic.sh`):**
   - As configured in [`IMPLEMENTATION_PLAN.md` (§2, line 87; §5, line 242)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L242), if directional ablation (`heretic-llm`) is applied to the merged FP16 checkpoint to eliminate false-positive refusals on legitimate Sub-GHz/NFC/GPIO hardware prompts, it must be treated as a separate experimental treatment and evaluated against the non-abliterated SFT checkpoint to verify **zero degradation** in C compilation rate or KL divergence before GGUF export (`export_gguf.sh`).

#### 5. Reproducible Experiment Tracking (`src/training/experiment_logger.py`)
Every training run writes an immutable `experiment_manifest.json` and logs step-level telemetry (TensorBoard / Weights & Biases + local JSONL):
- Exact Git commit SHA of `FlipperDev AI` and `Momentum-Firmware` (`d3f89dfe`)
- SHA-256 hash of `train.jsonl` and `val.jsonl`
- Base model Hugging Face revision hash
- Full hyperparameter config (`qlora_unsloth_config.yaml`)
- Step-by-step training loss, validation perplexity, token throughput (`tok/sec`), peak GPU VRAM (`torch.cuda.max_memory_allocated()`), wall-clock duration, and compute cost.

#### 6. Future Preference Optimization Gate (DPO / GRPO)
- DPO or reinforcement learning is **strictly deferred** until SFT demonstrates statistically significant improvement (`Configuration D > Configuration B`).
- If introduced later, preference pairs `(y_win, y_lose)` will be constructed solely from **executable evidence** (`y_win` passes `ufbt` compilation + `cppcheck` + AST resource audit + requirement checks; `y_lose` fails compilation or leaks Furi records)—never from subjective LLM judge scores or trivial empty-stub programs that merely compile.

---

### 4.4 Subsystem D: Custom Agent Harness (Single-Agent First)

While [`IMPLEMENTATION_PLAN.md` (§3)](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L122-L151) outlines both Scout discovery and Builder compilation tools, we will architect `src/harness/` first as a **deterministic, single-agent execution loop** with a provider-agnostic model interface (`ModelClient` supporting local `vLLM`, `Ollama`, or Hugging Face `transformers`/`peft` endpoints) and strict tool sandboxing.

#### 1. Initial Authorized Tool Suite (Pydantic-Validated Schemas)

| Tool Name | Input Schema | Execution Constraint & Sandbox Policy | Underlying Module |
| :--- | :--- | :--- | :--- |
| `read_project_file` | `path: str`, `start_line: int`, `end_line: int` | Path resolved with `Path.resolve()`; must reside strictly inside authorized workspace or read-only `Momentum-Firmware/`. | `src/harness/tools/filesystem.py` |
| `inspect_directory` | `path: str`, `max_depth: int = 2` | Read-only directory tree listing within authorized workspace. | `src/harness/tools/filesystem.py` |
| `search_firmware_docs` | `query: str`, `top_k: int = 5` | Queries the version-pinned Momentum + 15 OFW markdown documentation index. Output wrapped in `<untrusted_context>` tags. | `src/harness/rag/doc_search.py` |
| `search_api_symbols` | `symbol_or_query: str`, `header_filter: Optional[str]`, `top_k: int = 5` | Queries the hybrid AST symbol & header index (`furi/`, `furi_hal/`, `lib/`). Replaces `search_momentum_headers` ([`IMPLEMENTATION_PLAN.md#L100`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L100)). | `src/harness/builder/header_search.py` |
| `write_workspace_file` | `relative_path: str`, `content: str` | Writes `.fam`, `.c`, `.h`, or `.js` **only** inside the isolated task workspace (`workspaces/<task_id>/`). Rejects `..`, symlinks, or binary payloads. | `src/harness/builder/app_scaffolder.py` |
| `compile_with_ufbt` | `app_dir: str`, `extra_flags: List[str] = []` | Runs `ufbt` in an isolated subprocess (`timeout=60s`, memory limit, network disabled) against the pinned Momentum SDK; parses `arm-none-eabi-gcc` output into structured `CompilerDiagnostic` objects (`file`, `line`, `col`, `severity`, `message`, `symbol_hint`). | `src/harness/builder/ufbt_compiler.py` |
| `run_static_and_unit_tests` | `app_dir: str` | Runs `cppcheck`, the AST Furi Resource Lifecycle Auditor, and any predefined unit tests for the task. | `src/harness/builder/verifier_tool.py` |
| `inspect_git_diff` | `workspace_dir: str` | Read-only `git status --short` and `git diff` inside the isolated workspace. | `src/harness/tools/git_inspector.py` |

*(Note: Hardware USB deployment via `deploy_to_flipper_usb` [`IMPLEMENTATION_PLAN.md#L105`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L105) and live GitHub cloning via Scout Tier 3 [`#L97`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L97) are gated behind explicit user approval flags and disabled by default during automated benchmarks).*

#### 2. Structured Agent State & Execution Loop (`src/harness/agent_loop.py`)
The harness maintains an authoritative `AgentExecutionState` Pydantic object backed by disk and Git history (never relying solely on conversational summaries):
- Fields: `task_id`, `original_spec`, `target_firmware_sha` (`d3f89dfe`), `workspace_path`, `model_id`, `adapter_version`, `rag_enabled`, `current_plan`, `retrieved_chunk_ids`, `file_modifications` (SHA-256 + git diff), `tool_call_history`, `compiler_diagnostics`, `static_analysis_results`, `iteration_count` (`max_iterations = 8`), `token_usage`, `validation_status`, and `unverified_claims_vs_facts`.
- Every final report clearly separates **Verified Environment Observations** (actual `ufbt` exit code, `.fap` binary size, `cppcheck` output, AST resource check) from model-generated commentary.

---

### 4.5 Subsystem E: Evaluation & Experimental Design

Before scaling fine-tuning, we will build `src/evaluation/benchmark_runner.py` to execute standardized, held-out development tasks across a **2×2 Factorial Experimental Matrix**:

| Configuration | Model Weights | Momentum Hybrid RAG (`search_api_symbols` + `search_firmware_docs`) | Agent Harness & `ufbt` Tool Budget | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Config A (Baseline - No RAG)** | Unmodified Base Model (`Qwen2.5-Coder-7B/14B`) | **Disabled** (File + `ufbt` tools only) | Fixed (`max_iterations = 8`, `temp = 0.1`) | Measures out-of-the-box parametric knowledge of Flipper C APIs. |
| **Config B (Baseline + RAG)** | Unmodified Base Model (`Qwen2.5-Coder-7B/14B`) | **Enabled** (Top-5 Hybrid + Rerank) | Fixed (`max_iterations = 8`, `temp = 0.1`) | Measures how much version-pinned RAG alone solves API drift without fine-tuning. |
| **Config C (Fine-Tuned - No RAG)** | QLoRA Fine-Tuned Model | **Disabled** (File + `ufbt` tools only) | Fixed (`max_iterations = 8`, `temp = 0.1`) | Isolates parametric improvements in Furi idioms, `.fam` manifests, and resource management from SFT. |
| **Config D (Fine-Tuned + RAG)** | QLoRA Fine-Tuned Model | **Enabled** (Top-5 Hybrid + Rerank) | Fixed (`max_iterations = 8`, `temp = 0.1`) | Evaluates the complete integrated FlipperDev AI system. |
| **Config E (Post-SFT Heretic Abliterated + RAG)** | QLoRA Merged + `heretic-llm` Directional Ablation | **Enabled** (Top-5 Hybrid + Rerank) | Fixed (`max_iterations = 8`, `temp = 0.1`) | Isolated post-Milestone 6 experiment testing whether refusal-vector ablation preserves 100% of Config D's compilation and verification accuracy while eliminating false-positive hardware refusals. |

#### 1. Held-Out Benchmark Suite (`data/benchmarks/held_out_tasks.jsonl`)
- **45 Held-Out Development Tasks** spanning all 11 capability families (`15 L1`, `15 L2`, `15 L3`), including novel combinations of capabilities (e.g., combining `SubGhz` frequency analyzer callbacks with a custom `Canvas` spectrum widget and `FlipperFormat` SD card preset loader) whose reference apps were **strictly excluded** from training and RAG example indexes.

#### 2. Objective Evaluation Metrics
1. **First-Attempt `ufbt` Build Success Rate (`Pass@1-Build`):** Percentage of tasks that compile with `0` errors and `0` warnings on the first `compile_with_ufbt` call.
2. **Final `ufbt` Build Success Rate (`Pass@8-Build`):** Percentage of tasks that compile cleanly within the 8-iteration self-healing budget.
3. **Functional & Static Verification Pass Rate (`Pass@8-Verified`):** Percentage of tasks that compile **and** pass `cppcheck`, the AST Furi Resource Lifecycle Auditor (zero leaked records/views), and task-specific requirement checks.
4. **Mean Repair Iterations:** Average number of `compile_with_ufbt` cycles required to resolve compiler errors.
5. **API Hallucination Rate:** Count of nonexistent `furi_*` / `furi_hal_*` functions, structs, or enum constants invoked per 1,000 lines of generated C code (measured by matching compiler `implicit declaration` / `undeclared identifier` diagnostics against the AST symbol table).
6. **Tool-Call Validity Rate:** Percentage of tool invocations that pass JSON schema and sandbox path validation on the first attempt.
7. **Efficiency & Cost:** Mean wall-clock latency, total prompt + completion tokens, and dollar cost per completed `.fap`.
8. **Regression Rate:** Percentage of tasks solved by Config B (Base + RAG) that fail in Config D (Fine-Tuned + RAG). Target: `< 2%`.

#### 3. Planned Ablation Studies
To ensure any improvement is rigorously attributed:
- **Retrieval Ablation:** Lexical BM25 (`SQLite FTS5`) only vs. Dense Vector only vs. Hybrid RRF vs. Hybrid RRF + Cross-Encoder Reranker.
- **Training Trajectory Ablation:** SFT trained on `instruct_to_solution` (final-answer code only) vs. SFT trained on `instruct_to_solution` + `compiler_error_repair` + `tool_trajectories`.
- **Dataset Scale Ablation:** 300-row Pilot vs. 900-row Intermediate vs. 1,800-row Full dataset.
- **Model Scale Ablation:** `Qwen2.5-Coder-7B-Instruct` vs. `Qwen2.5-Coder-14B-Instruct`.
- **Post-Processing Ablation:** Standard QLoRA merged checkpoint vs. `heretic-llm` directional-ablated checkpoint.

---

### 4.6 Subsystem F: Continuous Improvement Pipeline

Every evaluation and production run writes a structured trace to `data/telemetry/traces/<run_id>.json`.
1. **Automated Failure Classifier (`src/continuous_improvement/failure_classifier.py`):**
   - Categorizes every non-passing or multi-iteration run into root-cause buckets:
     - `RETRIEVAL_MISS` (Required symbol was not in retrieved Top-K context)
     - `HALLUCINATED_SIGNATURE` (Symbol was in context, but model passed wrong arguments)
     - `RESOURCE_LEAK` (Compiled via `ufbt`, but failed AST resource lifecycle teardown check)
     - `MANIFEST_ERROR` (Invalid `application.fam` `requires` or `fap_libs`)
     - `TOOL_SCHEMA_ERROR` (Malformed tool JSON or path violation)
2. **Targeted Curriculum Feedback:**
   - When a failure category exceeds 5% of runs, the curriculum generator synthesizes targeted `compiler_error_repair` and `rag_api_reasoning` examples specifically covering those symbols/patterns for the next dataset version (`v1.1`, `v1.2`, etc.).
3. **Deployment Promotion Gate:**
   - No newly trained adapter (`adapter_vN`) replaces the active baseline unless it demonstrates a statistically significant improvement in `Pass@8-Verified` on the held-out benchmark with **zero regressions** on `L1` foundational tasks.

---

## 5. Engineering Deliberation: Teacher Pipeline & Azure \$100 Budget Allocation (Estimates)

The models, subscription access, cloud availability, prices, and throughput in this section are planning assumptions. Recheck them when Milestones 5–6 begin; do not treat the quoted costs or durations as verified build results.

### 5.1 Leveraging Your Gemini Pro & ChatGPT Plus Subscriptions Safely and Efficiently

Following our core principle (**"Do not assume a model available in a conversational interface is available programmatically; verify model availability, API compatibility, usage terms, and costs before selecting a provider"**):

#### 1. Technical Reality: Consumer Subscriptions vs. Programmatic APIs
- **ChatGPT Plus (\$20/mo) & Gemini Advanced/Pro Consumer Plans:** Consumer subscriptions do **not** grant paid OpenAI Platform (`api.openai.com`) or Google Cloud Vertex AI billing credits. Furthermore, automating consumer web UIs via headless browser scraping or session-cookie hijacking violates provider Terms of Service, triggers Cloudflare/CAPTCHA blocks, and is completely non-reproducible.
- **How We Can Legitimately and Efficiently Use Your Existing Subscriptions for \$0.00:**
  Because **Path 1 (Reverse-Prompt Distillation)** never requires the Teacher LLM to output the C code (the C code is already 100% locally extracted from [`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware), and the Teacher only outputs a ~250-token JSON object containing `developer_prompt` and `architectural_explanation` per chunk), we can combine **three sanctioned, zero-dollar channels** that use your accounts directly:

| Channel | How It Works with Your Subscriptions | Throughput & Role in Subsystem B | Cost |
| :--- | :--- | :--- | ---: |
| **Channel 1: Direct Antigravity IDE Agent + Subagents (`Gemini 4 Argon`)** | You are already running **Gemini 4 Argon** inside this IDE workspace with native file read/write tools, `ufbt` execution, and parallel `invoke_subagent` support. I can directly read the extracted Momentum chunks in `data/raw_chunks/`, run `ufbt` and `cppcheck` locally, and write the verified JSONL records to `data/distilled/`. | **Primary Engine for the 300-Row MVP Pilot + Path 2 Multi-Turn `ufbt` Repair Trajectories** (since I can execute the real `ufbt` compiler in-loop). | **\$0.00** (Included in your current session) |
| **Channel 2: Google AI Studio Free API Tier (`GEMINI_API_KEY`)** | Every Google account (including your Gemini Pro account) can generate a free-tier API key at `aistudio.google.com` that provides programmatic REST access to `gemini-2.5-flash` / `gemini-2.5-pro` (up to 1,500 free requests/day with rate-limiting). `src/data_pipeline/reverse_distill.py` will include a built-in token-bucket rate limiter matching the free tier. | **Automated Background Distiller for Bulk Path 1 Chunks** (can process 500–1,500 ground-truth chunks/day automatically in the background). | **\$0.00** |
| **Channel 3: High-Density Batch-Packet Exporter for ChatGPT Plus & Gemini Pro Web (`batch_packet_io.py`)** | Because Gemini Pro (1M–2M token context window) and ChatGPT Plus (`GPT-4o` / `o1` / `o3-mini` with file upload) accept large file uploads, `src/data_pipeline/batch_packet_io.py` packs **25 to 50 ground-truth Momentum app summaries/headers into a single `.md`/`.json` upload packet**. You upload 1 packet file into Gemini Pro or ChatGPT Plus, and it returns a downloadable JSON array of **25–50 `developer_prompt` + `architectural_explanation` items at once**. | **Fast Bulk Generation for 1,800 Rows:** At 30 rows per packet, generating 1,500 rows takes only **~50 total prompts** (easily completed across 2–3 sittings in Gemini Pro + ChatGPT Plus). Our local importer (`batch_packet_io.py --import`) then validates the JSON and stitches the exact ground-truth Momentum C code automatically. | **\$0.00** |

> [!TIP]
> **Why Channel 1 + Channel 2 + Channel 3 is Superior to Single-Row Copy-Pasting:**
> Nobody wants to copy-paste 1,800 times into a chat window. By having `batch_packet_io.py` bundle 30 ground-truth Momentum apps per file upload—and only asking ChatGPT Plus / Gemini Pro to output the compact JSON array of `[{chunk_id, developer_prompt, architectural_explanation}, ...]` while `export_chatml.py` stitches the untouched C code locally—each chat turn produces **30 complete training rows (~120,000 tokens of final stitched training data)** with zero code truncation risk.

---

### 5.2 Revised Azure \$100 Credit Budget Deliberation (100% Dedicated to GPU Compute)

By shifting 100% of Teacher data generation to your existing subscriptions (**\$0.00 Azure API spend**), your entire **\$100.00 Azure credit** is freed up for GPU training, post-SFT ablation, and evaluation—giving us more than **2.5× the GPU runway** we need.

#### 1. Local Mac vs. Azure GPU Workload Split
- **Run Locally on Your Mac (\$0.00 Cloud Cost):**
  - **Subsystem A:** Corpus extraction, Tree-Sitter C parsing, AST `.fam` parsing, SQLite FTS5 indexing, and local dense embedding generation (`src/data_pipeline/` & `src/harness/rag/`).
  - **Subsystem B:** Teacher data generation (via Channels 1, 2, and 3 above), `ufbt` compilation checks, `cppcheck`, and AST Furi Resource Lifecycle auditing (`ufbt` runs natively on macOS and compiles a Flipper `.fap` in ~1.5–3 seconds).
  - **Subsystem D:** Agent harness state machine and tool sandbox unit tests.
- **Run on Azure GPU VM (Strictly Metered Training, Heretic Ablation & Heavy vLLM Benchmark Runs):**
  - **Subsystem C:** QLoRA SFT training (`train_qlora_unsloth.py`), FP16 weight merging (`merge_fp16.py`), post-Milestone 6 `heretic-llm` directional ablation (`run_heretic.sh`), and GGUF quantization (`export_gguf.sh`).
  - **Subsystem E:** High-throughput batch inference (`vLLM`) across the 45 held-out benchmark tasks for Configurations A, B, C, D, and E.

#### 2. Azure GPU SKU Comparison & Cost Breakdown

| Azure VM SKU | GPU Hardware | On-Demand Rate (Pay-As-You-Go) | Spot Rate (Est.) | Time for 300-Row Pilot + 1,800-Row Full SFT (14B) + Eval + Heretic | Total Compute Cost (On-Demand) | Total Compute Cost (Spot) | Recommendation |
| :--- | :--- | ---: | ---: | :---: | ---: | ---: | :--- |
| **`Standard_NC24ads_A100_v4`** | **1× NVIDIA A100 (80 GB PCIe)**, 24 vCPU, 220 GB RAM | **~\$3.67 / hr** | **~\$0.68 – \$1.10 / hr** | **~8.5 hrs total** (0.5h Pilot + 2.5h Full 14B SFT + 1.5h Heretic Optuna + 3.0h vLLM Eval + 1.0h setup/export) | **~\$31.20** | **~\$7.50** | **PRIMARY RECOMMENDATION:** 80GB VRAM runs `Qwen2.5-Coder-14B` at `seq_len=8192` with zero OOM risk and fast `bfloat16` tensor cores. |
| **`Standard_NV36ads_A10_v5`** | **1× NVIDIA A10 (24 GB)**, 36 vCPU, 220 GB RAM | **~\$1.20 – \$1.45 / hr** | **~\$0.35 – \$0.50 / hr** | **~16.0 hrs total** (slower FP16/BF16 throughput; tight 24GB VRAM ceiling for 14B at `seq_len=8192`) | **~\$21.00** | **~\$6.80** | **FALLBACK IF A100 QUOTA LOCKED:** Requires `r=32` with aggressive Unsloth gradient checkpointing or dropping to `7B`. |

#### 3. Complete \$100.00 Azure Budget Allocation Plan (Zero-API-Spend Edition)

| Budget Category | Allocated Budget | Engineering Controls to Prevent Overrun |
| :--- | ---: | :--- |
| **1. Teacher LLM Synthetic Data Generation** | **\$0.00** | Executed via Antigravity IDE (`Gemini 4 Argon`), Google AI Studio free tier, and `batch_packet_io.py` multi-chunk file uploads to your **Gemini Pro** & **ChatGPT Plus** subscriptions. |
| **2. Primary Azure GPU Run (`Standard_NC24ads_A100_v4`)** | **\$35.00** (Up to 9.5 hrs On-Demand or ~35+ hrs Spot) | Covers the 300-row Pilot SFT, 1,800-row Full 14B SFT, FP16 merge, `heretic-llm` Optuna ablation, GGUF export, and `vLLM` evaluation across Configs A–E. Auto-deallocate wrapper (`az vm deallocate`) stops billing immediately on script completion. |
| **3. Ablation & Continuous Improvement GPU Budget (Round 2 & 3)** | **\$30.00** (~8.0 additional A100 hrs On-Demand) | Because we saved \$35 on Teacher APIs, we can afford full hyperparameter ablations (`7B` vs. `14B`, rank `r=16` vs. `32` vs. `64`, and Subsystem F continuous-improvement retraining). |
| **4. Azure Storage & Bandwidth (Ephemeral OS Disk)** | **\$5.00** | Delete Managed Disk immediately after syncing `.safetensors` adapter (~600 MB) and `Q4_K_M`/`Q5_K_M` GGUF (~8.5 GB) back to your Mac. |
| **5. Unallocated Safety Reserve** | **\$30.00** | Untouched buffer ensuring total Azure spend stays around ~\$40–\$70 max. |
| **TOTAL** | **\$100.00** | **Hard budget alerts configured at \$35.00, \$50.00, and \$75.00 in Azure Cost Management.** |

---

### 5.3 Summary of Locked Architectural Decisions

| Decision Area | Locked Choice | Rationale & Verification |
| :--- | :--- | :--- |
| **1. Firmware Target & SDK Pin** | **Strictly `Momentum-Firmware` (`d3f89dfe`)** + 15 missing OFW docs (`66613d2b`). Skip `applications/external` submodule. | Matches local workspace; avoids third-party code drift and keeps corpus 100% authoritative. |
| **2. Student Foundation Model** | **`Qwen/Qwen2.5-Coder-14B-Instruct`** (Primary on Azure A100 80GB) + **`Qwen/Qwen2.5-Coder-7B-Instruct`** (Fast baseline & scale ablation). | 14B fits comfortably in an Azure A100 80GB (`NC24ads_A100_v4`) for ~\$9.20 per 2.5-hour full training run, while exported `Q4_K_M` / `Q5_K_M` GGUF weights (~8.5–10 GB) run fast locally on your Mac afterwards. |
| **3. Teacher Data Generation Strategy** | **Subscription-Powered Hybrid Pipeline (\$0.00 Cost):** Direct IDE generation (`Gemini 4 Argon`) + Google AI Studio free API tier + `batch_packet_io.py` (30 chunks/packet) for **Gemini Pro** & **ChatGPT Plus** file uploads. | Eliminates API costs completely while preserving 100% ground-truth Momentum C code stitching and `ufbt` compiler verification. |
| **4. RAG Architecture** | **Local SQLite FTS5 (BM25 + AST Symbol Table) + Local Code Embeddings + RRF + Reranker** (Runs 100% locally on Mac for \$0). | Zero cloud database cost; sub-50ms latency; evaluated on our 100-query benchmark. |
| **5. Heretic Ablation Isolation** | **Isolated as Post-Milestone 6 Configuration E (`run_heretic.sh`)**. | Milestone 6 evaluates pure QLoRA SFT (**Configs A, B, C, D**). Only after Config D passes verification do we apply `heretic-llm` directional ablation (**Config E**) and run the identical held-out benchmark to prove zero regression in C compilation or resource safety. |

---

## 6. Minimum Viable Product (MVP) Proposal

To validate the central technical hypothesis before scaling the dataset or committing the full compute budget, the **MVP End-to-End System** consists of:

1. **Pinned Momentum Corpus & Hybrid Retriever (Local Mac, \$0):** Indexes [`Momentum-Firmware/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/Momentum-Firmware) (`applications/`, `furi/`, `targets/f7/furi_hal/`, `lib/subghz/`, `lib/nfc/`, `lib/infrared/`, `lib/toolbox/`, `documentation/`) + the 15 OFW markdown docs with the strict bloat filter ([`IMPLEMENTATION_PLAN.md` §1.3](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/IMPLEMENTATION_PLAN.md#L45-L56)), evaluated on a **50-query MVP Retrieval Benchmark**.
2. **Minimal Single-Agent Harness (`src/harness/`, Local Mac, \$0):** Connects an OpenAI-compatible inference endpoint (`vLLM` / `Ollama` / HF) to 6 essential tools (`read_project_file`, `write_workspace_file`, `search_api_symbols`, `search_firmware_docs`, `compile_with_ufbt`, `run_static_and_unit_tests`).
3. **20-Task Held-Out MVP Benchmark (`src/evaluation/`):** Evaluates **Config A** (Base Model - No RAG) and **Config B** (Base Model + RAG) to establish our true empirical baseline.
4. **300-Row Verified Pilot Dataset & First QLoRA Run (< \$6 API +Compute):** Generates 200 ground-truth reverse-distilled examples + 100 `ufbt`-verified tool/compiler-repair trajectories, fine-tunes the student model via QLoRA (~30 mins on Azure A100 = ~\$1.85), and evaluates **Config C** (Fine-Tuned - No RAG) and **Config D** (Fine-Tuned + RAG) on the exact same 20-task held-out benchmark.

**MVP Go/No-Go Criterion:** Config D must improve `Pass@8-Verified` by **$\ge 15\%$ absolute** over Config B and reduce the **API Hallucination Rate by $\ge 50\%$** before we spend the remaining ~\$25–\$30 of budget to scale to the full 1,800-row dataset and run the isolated **Configuration E (`heretic-llm`)** ablation.

---

## 7. Milestone 1 Specification & Verified Completion Report

All architectural, budgetary, and executable verification criteria for **Milestone 1** are now satisfied and tested:

### Milestone 1 Acceptance Criteria & Verification Tests
- [x] **AC 1.1 (Architecture, Model & \$100 Budget Sign-Off):** Resolved in §1.3 and §5.1–5.3 above.
- [x] **AC 1.2 (Zero-Bloat Corpus Manifest):** Implemented in [`src/flipperdev/data_pipeline/audit_and_extract.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/data_pipeline/audit_and_extract.py) and [`src/flipperdev/data_pipeline/corpus_filter.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/data_pipeline/corpus_filter.py), verified by [`tests/test_bloat_filter.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/tests/test_bloat_filter.py). Extracts **2,619 deterministic records** (`2,604` from `Momentum-Firmware` at `d3f89dfe` + `15` backfilled developer/test docs from `flipperzero-firmware` at `66613d2b`, totaling `13,833,666` bytes across `399,473` lines; `content_digest = 47a5f7af0a575780a5d7f07aa9ee5e4bcf987b3c3dca1094642e55a1c8941dd5`) with `0` leaked bloat paths or binary files.
- [x] **AC 1.3 (100% `application.fam` AST Parse Rate):** Implemented in [`src/flipperdev/data_pipeline/fam_parser.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/data_pipeline/fam_parser.py) and verified by [`tests/test_fam_parser.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/tests/test_fam_parser.py). Parses all **91 `application.fam` files** (**256 active `App()` entries**, 185 standalone `.fap`/`.fal` buildable targets; the 257th line in raw grep was a commented-out `# App(` in `subghz/application.fam`) with `0` parse errors and `0` `eval()`/`exec()` calls.
- [x] **AC 1.4 (`ufbt` Executable Verification Gate):** Implemented in [`src/flipperdev/verification/ufbt_env.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/verification/ufbt_env.py) and verified in [`tests/test_bloat_filter.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/tests/test_bloat_filter.py). Pins the exact Momentum SDK zip (`flipper-z-f7-sdk-mntm-dev-d3f89dfe.zip`, API `87.1`, SHA-256 `238db260ee7e8f6e9a79dd1c760e07a832351a7d92d896b4cb19082f8548b2c1`) + ARM GCC toolchain (`v39`) inside `.ufbt/` and compiles `applications/examples/example_view_dispatcher` offline into a verified `3,304`-byte `.fap` binary (`returncode = 0`, `APPCHK Target: 7, API: 87.1`), plus a negative build test verifying that hallucinated C calls fail compilation and yield structured `CompilerDiagnostic` objects.

---

## 8. Milestone 2 Implementation Record (Subsystem A: Firmware Knowledge Base & Hybrid RAG)

Implemented in [`src/flipperdev/rag/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/rag) with 16 verification and regression tests in [`tests/test_rag_milestone2.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/tests/test_rag_milestone2.py). All 11 findings from the [`MILESTONE_2_REVIEW.md`](MILESTONE_2_REVIEW.md) snapshot (`8733af0`) have been resolved and verified via `make gate-2` at commit `0e01c93`.

### 8.1 Acceptance Criteria Verification Summary (Post-Gate 2 Rebuild at `0e01c93`)

| Criterion | Requirement | Verified Outcome |
| :--- | :--- | :--- |
| **1. Structural Parsing** | All eligible source records processed; Stage 1 separated from Stage 2; failures explicitly reported | **2,619 / 2,619 records processed** (`0` unprocessed) into **27,504 chunks** (`chunks_digest = 6841ae1f7e1b791a012bcfb1faa4164e5eef6eb844b81d2ae8fa31590e795b44`). Macros in mutually exclusive `#ifdef/#elif/#else` branches are never coalesced. All `698` files with partial `tree-sitter-c` error nodes are explicitly listed in `chunker_summary.json`. |
| **2. Provenance** | Every chunk traceable to source, revision, and 1-based line range | `100.0%` of chunks carry `source_path`, `git_commit` (`d3f89dfe` or `66613d2b`), `git_blob_sha`, `start_line`, `end_line`, and `license`. Adjacent Markdown sections have strictly non-overlapping line ranges (`0` overlapping pairs across all 528 adjacent section pairs). |
| **3. Symbol Resolution** | Evidence-backed links; unresolved relationships explicitly tracked | **28,735 symbol links** resolved in Stage 2: `18,441` `resolved_unique`, `8,354` `header_only_inline`, `381` `resolved_ambiguous`, and `1,559` `unresolved` (including `extern` variable declarations without definitions). Variable `symbol_kind="variable"` is preserved. |
| **4. API Compatibility** | Export status in `targets/f7/api_symbols.csv` (`v87.1`) enforced consistently across all channels | Indexed **3,190 `exported` (`+`)** symbols, **1,149 `private` (`-`)** symbols, and **335 SDK-exported headers** (matched by verified SDK root paths, never by basename). Canonical `is_sdk_compatible` / `SDK_EXPORT_COMPATIBLE_SQL` excludes all 1,149 private symbols and unexported headers across exact, filename, BM25, dense, and hybrid RRF channels when `require_exported=True`. |
| **5. Lexical Baseline** | Exact symbol and BM25 retrieval operational in SQLite FTS5 | Operational in [`src/flipperdev/rag/lexical_index.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/rag/lexical_index.py). Achieves **`1.000` Hit@1** on exact symbol queries and **`1.000` Both-Decl-and-Impl@5** on header/implementation discovery under the strict symbol-aware scorer. |
| **6. Dense Retrieval** | Demonstrable value relative to lexical baseline; candidate models compared with validated cache fingerprints | Compared `BAAI/bge-small-en-v1.5` (`fingerprint = 9f7c1f87...`) and `sentence-transformers/all-MiniLM-L6-v2` (`fingerprint = 47746ead...`) across **5,505 SDK-compatible chunks**. Dense caches verify the backing SQLite index and corpus/pin/formatter/model fingerprint before load. |
| **7. Hybrid Retrieval** | Reproducible RRF fusion, per-file diversity cap, and strict token-budgeted context assembly | Implemented in [`src/flipperdev/rag/hybrid_index.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/rag/hybrid_index.py). Lifts overall Dev **Hit@5 from `0.740` (Lexical+Exact) to `0.880` (+14.0%)** and **PathRecall@5 from `0.7133` to `0.8067`** while preserving `1.000` Exact Symbol Hit@1. `assemble_context` strictly enforces token budgets across small and large limits including separators and truncation markers. |
| **8. Categorized Benchmark** | 50 dev queries + 10 separate held-out evaluation queries across 4 categories with verified ground truth | Implemented in [`src/flipperdev/rag/benchmark.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/rag/benchmark.py) (`18` `exact_symbol`, `16` `nl_api_description`, `13` `header_impl_discovery`, `13` `multi_concept_app_dev`). `validate_benchmark_queries_against_db` verifies 100% of ground-truth paths and symbols exist in the corpus before scoring. |
| **9. Firmware Integrity** | Enforced at ingestion, index build, and retriever load | `validate_manifest_records_against_pin` verifies commit SHAs, `pin_version`, OFW backfill allowlist, git tree path-to-blob membership, and SDK `api_version` (`87.1`); `validate_sqlite_index_against_pin` rejects stale or unverified SQLite indexes on open. |
| **10. Stage Latency Budgets** | Genuine cold-start (fresh retriever/embedder initialization + first query) and warm-query latency per stage | Exact Warm P95: **`0.22 ms`** (Cold: `10.02 ms`); BM25 Warm P95: **`10.77 ms`** (Cold: `15.87 ms`); Dense Warm P95: **`3.20–6.21 ms`** (Cold: `320.22–324.47 ms`); Hybrid RRF Warm P95: **`22.59–27.80 ms`** (Cold: `162.57–187.51 ms`). |

### 8.2 Corrected Quantitative Benchmark Comparison (50 Dev Queries + 10 Held-Out Queries)

| Retrieval Mode | Split | Hit@1 | Hit@5 | Hit@10 | PathRecall@5 | MRR@10 | Exact Sym Hit@1 | NL API Hit@5 | Header+Impl Hit@5 | Multi-Concept Hit@5 | Cold 1st Query | Warm P95 |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Exact Symbol Only** | Dev (50) | 0.600 | 0.620 | 0.640 | 0.5733 | 0.6089 | **1.000** | 0.154 | **1.000** | 0.273 | 10.02 ms | **0.22 ms** |
| **BM25 Only (FTS5)** | Dev (50) | 0.600 | 0.720 | 0.820 | 0.6933 | 0.6518 | **1.000** | 0.462 | **1.000** | 0.364 | 15.87 ms | **10.77 ms** |
| **Lexical + Exact Baseline** | Dev (50) | 0.640 | 0.740 | 0.840 | 0.7133 | 0.6807 | **1.000** | 0.462 | **1.000** | 0.455 | 17.18 ms | **15.54 ms** |
| **Dense (`all-MiniLM-L6-v2`)** | Dev (50) | 0.620 | 0.860 | 0.920 | 0.7833 | 0.7200 | 0.867 | 0.692 | **1.000** | **0.909** | 324.47 ms | **3.20 ms** |
| **Dense (`bge-small-en-v1.5`)** | Dev (50) | 0.640 | **0.880** | **0.960** | 0.7967 | 0.7227 | **1.000** | **0.769** | **1.000** | 0.727 | 320.22 ms | **6.21 ms** |
| **Hybrid RRF (`all-MiniLM-L6-v2`)** | Dev (50) | 0.660 | **0.880** | 0.940 | 0.7967 | 0.7367 | **1.000** | 0.692 | **1.000** | **0.818** | 162.57 ms | **22.59 ms** |
| **Hybrid RRF (`bge-small-en-v1.5`)** | Dev (50) | **0.680** | **0.880** | 0.940 | **0.8067** | **0.7439** | **1.000** | **0.769** | **1.000** | **0.818** | 187.51 ms | **27.80 ms** |
| **Held-Out (`lexical_plus_exact`)** | Held-Out (10) | **0.700** | **0.800** | **0.900** | **0.7000** | **0.7625** | **1.000** | 0.333 | **1.000** | **1.000** | 23.33 ms | **24.69 ms** |
| **Held-Out (`bge-small` Hybrid RRF)** | Held-Out (10) | **0.700** | **0.800** | **0.900** | **0.7000** | **0.7625** | **1.000** | 0.333 | **1.000** | **1.000** | 168.38 ms | **27.18 ms** |

---

## 9. Milestone 3 Implementation Record (Subsystem D: Baseline Coding Agent Harness)

Implemented in [`src/flipperdev/harness/`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/harness) with **8 passing tests** in [`tests/test_harness_milestone3.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/tests/test_harness_milestone3.py). The demonstration synthesis and repair builds verify the harness path. Independent held-out coding results for Configs A/B belong to Milestone 4 and have not been recorded here.

### 9.1 Acceptance Criteria Verification Summary

| Criterion | Requirement | Verified Outcome |
| :--- | :--- | :--- |
| **1. Model Contract** | Provider-neutral interface (`ModelAdapter`) normalizing tool calls, results, usage, latency, and errors across replay and real backends | Implemented in [`src/flipperdev/harness/model_contract.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/harness/model_contract.py) with `DeterministicReplayAdapter`, `OllamaNativeAdapter` (`/api/chat`), and `OpenAIResponsesAdapter` (`/v1/responses`). The exact same `REPAIR_TASK` executed unchanged across `DeterministicReplayAdapter` and live local `OllamaNativeAdapter` (`qwen3.5:4b-mlx`), both reaching `COMPLETED_VERIFIED`. |
| **2. Tool Validation** | Invalid tool arguments rejected before execution (`extra="forbid"`, malformed JSON, unknown tool) | Implemented in [`src/flipperdev/harness/sandbox_tools.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/harness/sandbox_tools.py) (`HarnessToolExecutor`). Returns `PermissionStatus.BLOCKED_INVALID_SCHEMA` / `BLOCKED_UNKNOWN_TOOL` with `side_effects_occurred = False`. |
| **3. Filesystem Sandbox** | Canonical path validation, anti-symlink escape checks, extension allowlist, size limits (`<= 256 KB`), atomic writes | Implemented in `WorkspaceSandbox` (`sandbox_tools.py`). Blocks `..` traversal, absolute paths, symlink escapes (`os.symlink` inside workspace pointing outside), `.sh`/`.py` files, and `>256 KB` writes; records `before_sha256` and `after_sha256` on atomic replacement. |
| **4. Build Isolation** | Compiler execution runs in an isolated environment with stripped env vars, POSIX `rlimit`, network denial, and hermetic SCons state | `run_isolated_ufbt_build` strips host environment variables, sets `RLIMIT_CPU` / `RLIMIT_FSIZE`, wraps `ufbt` in macOS Seatbelt `(deny network*)` when permitted, and clears `.ufbt/build` + `.sconsign.dblite` + `dist/` before each build so cached artifacts never bleed across runs. |
| **5. RAG Integration** | Read-only retrieval tools return provenance-complete context wrapped in `<untrusted_context>` | `search_api_symbols` and `search_firmware_docs` query `HybridRetriever` (`?mode=ro`), record `retrieved_chunk_ids` and `retrieved_revisions`, and wrap content in `<untrusted_context>` while enforcing tool permissions in Python. |
| **6. Compiler Diagnostics** | Structured `arm-none-eabi-gcc` error/warning extraction | Real GCC errors (e.g., wrong-arity `furi_timer_alloc` call) are parsed into structured `{file, line, column, severity, message, warning_flag}` objects and used by the agent to repair broken C code. |
| **7. Resource Diagnostics** | Static resource-lifecycle diagnostic analyzer produces findings with explicit confidence levels and documented limitations | Implemented in [`src/flipperdev/harness/resource_diagnostics.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/harness/resource_diagnostics.py). Detects `FZ_RES_001` (`HIGH` confidence: missing `*_free` / `furi_record_close`), `FZ_RES_002` (`MEDIUM` confidence: intra-procedural early-return leak hazard), `FZ_RES_003` (`HIGH` confidence: blocking `furi_delay_*` inside `Canvas*` draw callback), and `FZ_RES_004` (`MEDIUM` confidence: call-count asymmetry), alongside explicit `documented_assumptions` and `documented_limitations`. |
| **8. Execution Traces** | Append-only JSONL trace separating `model_proposal`, `harness_actions`, `environment_observations`, and `verified_outcome` | Implemented in [`src/flipperdev/harness/agent_loop.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/harness/agent_loop.py) (`TraceStepEntry` written to `trace.jsonl` + `trace_summary.json`). |
| **9. Stopping Conditions** | Explicit termination states (`COMPLETED_VERIFIED`, `REPEATED_FAILURE_DETECTED`, `MAX_ITERATIONS_REACHED`, etc.) and refusal of unverified self-completion | Verified in `test_ac3_9_stopping_conditions_and_premature_completion_rejection`: premature completion without a passing `.fap` build is rejected by the harness verification gate, and 3 identical consecutive build failures trigger `REPEATED_FAILURE_DETECTED`. |
| **10. End-to-End Task** | Novel synthesis and repair tasks (distinct from `example_view_dispatcher` and Milestone 2's RAG benchmark) compiled into verified `.fap` binaries | Implemented in [`src/flipperdev/harness/coding_benchmark.py`](file:///Users/nealdamireddy/Documents/ChatGPT/flipper%20zero/src/flipperdev/harness/coding_benchmark.py): synthesizes `periodic_tick_counter.fap` (`2,864` bytes) and repairs `broken_stopwatch_app.fap` (`2,464` bytes) across both `DeterministicReplayAdapter` and live local `OllamaNativeAdapter` (`qwen3.5:4b-mlx`). |


