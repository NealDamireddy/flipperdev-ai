"""Milestone 5: Synthetic-Data Dry-Run Pipeline and Multi-Stage Verification Suite.

Implements the teacher-packet synthesis and verification pipeline across:
- **Bucket A**: Native C `.fap` applications (`native_app_synthesis`) and multi-turn compiler-error
  repair trajectories (`compiler_error_repair`).
- **Bucket B**: Furi OS primitives and STM32WB55 `furi_hal_*` hardware abstraction APIs
  (`furi_hal_api_usage`), verified by compiling minimal `ufbt` harness applications.
- **Bucket C**: Sub-GHz protocol decoders/encoders and Flipper JS (`mjs`) SDK scripts
  (`subghz_or_js_sdk`).

Every candidate undergoes a deterministic 7-gate verification pipeline:
1. **Pinned Provenance & Origin Gate**: Verifies `origin_type == "pinned_corpus"` and cross-checks
   `git_commit`, `git_blob_sha`, and `sha256` against `data/corpus/manifest.jsonl` and the pinned
   `Momentum-Firmware` files on disk.
2. **License Gate**: Rejects unapproved or unverified licenses (`UNLICENSED`, `NEEDS_REVIEW`).
3. **Held-Out Task-Family Contamination Gate**: Uses `check_candidate_against_held_out_families`
   from `flipperdev.evaluation.held_out_benchmark` (`HELD_OUT_TASK_FAMILIES`) to block family,
   path, or symbol leakage into training data.
4. **Anti-Truncation Gate**: Rejects placeholders (`// ...`, `/* TODO */`, `// rest of implementation`)
   and stitches assistant responses directly from exact ground-truth files.
5. **SDK Export & Hallucination Gate**: Uses `SdkSymbolOracle` against `targets/f7/api_symbols.csv`
   (`v87.1`) to reject private or hallucinated Flipper SDK calls.
6. **Executable `ufbt` Compilation & `application.fam` AST Gate**: Parses manifests via
   `parse_fam_source` and compiles C workspaces in isolated `ufbt` sandboxes (`run_isolated_ufbt_build`).
   For `compiler_error_repair` rows, also verifies that `initial_broken_files` genuinely fail `ufbt`.
7. **Static Resource-Lifecycle & Deduplication Gate**: Runs `analyze_workspace_resources` (`FZ_RES_001`
   through `FZ_RES_004`) and normalized SHA-256 content deduplication.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from flipperdev.config import PROJECT_ROOT, load_firmware_pin
from flipperdev.data_pipeline.fam_parser import FamParseError, parse_fam_source
from flipperdev.evaluation.held_out_benchmark import (
    HELD_OUT_TASK_FAMILIES,
    SdkSymbolOracle,
    check_candidate_against_held_out_families,
)
from flipperdev.harness.agent_loop import extract_non_comment_c_identifiers
from flipperdev.harness.resource_diagnostics import analyze_workspace_resources
from flipperdev.harness.sandbox_tools import run_isolated_ufbt_build

DEFAULT_MANIFEST_PATH = PROJECT_ROOT / "data" / "corpus" / "manifest.jsonl"
DEFAULT_DRY_RUN_OUT_DIR = PROJECT_ROOT / "data" / "pilot_dry_run"

APPROVED_LICENSES: frozenset[str] = frozenset(
    {"GPL-3.0", "MIT", "BSD-3-Clause", "BSD-2-Clause", "Apache-2.0", "ISC"}
)

TRUNCATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"//\s*\.\.\.", re.IGNORECASE),
    re.compile(r"/\*\s*\.\.\.\s*\*/", re.IGNORECASE),
    re.compile(r"rest of implementation", re.IGNORECASE),
    re.compile(r"remaining code here", re.IGNORECASE),
    re.compile(r"TODO:\s*implement", re.IGNORECASE),
    re.compile(r"\.\.\.\s*omitted", re.IGNORECASE),
)

BucketType = Literal["A", "B", "C"]
TaskCategoryType = Literal[
    "native_app_synthesis",
    "compiler_error_repair",
    "furi_hal_api_usage",
    "subghz_or_js_sdk",
]
OriginType = Literal["pinned_corpus", "external_discovery_lead"]


class CandidateVerification(BaseModel):
    """Structured result of running all Milestone 5 verification gates on a candidate."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provenance_verified: bool
    license_verified: bool
    family_leakage_clean: bool
    truncation_clean: bool
    api_compatibility_clean: bool
    unavailable_api_calls: list[str] = Field(default_factory=list)
    ufbt_build_ran: bool
    ufbt_build_succeeded: bool
    fap_artifacts: list[dict[str, Any]] = Field(default_factory=list)
    compiler_error_count: int = 0
    resource_diagnostics_passed: bool
    resource_finding_count: int = 0
    duplicate_detected: bool = False
    initial_broken_state_verified: bool = True
    initial_broken_error_count: int = 0


class PilotCandidateRecord(BaseModel):
    """Provenance-grounded synthetic candidate record for Milestone 5 pilot dry-run."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str
    bucket: BucketType
    task_category: TaskCategoryType
    task_family: str
    origin_type: OriginType
    source_repo: str
    repo_key: str
    source_paths: list[str]
    git_commit: str
    git_blob_shas: dict[str, str]
    sha256_hashes: dict[str, str]
    license: str
    pin_version: int
    developer_prompt: str
    architectural_explanation: str
    exact_answer_files: dict[str, str]
    initial_broken_files: dict[str, str] = Field(default_factory=dict)
    chatml_messages: list[dict[str, str]]
    deduplication_hash: str
    verification: CandidateVerification
    accepted: bool
    rejection_reasons: list[str] = Field(default_factory=list)


class RawCandidateSeed(BaseModel):
    """Input seed before running the verification and stitching pipeline."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str
    bucket: BucketType
    task_category: TaskCategoryType
    task_family: str
    origin_type: OriginType
    source_repo: str
    repo_key: str
    source_paths: list[str]
    git_commit: str
    git_blob_shas: dict[str, str]
    sha256_hashes: dict[str, str]
    license: str
    pin_version: int
    developer_prompt: str
    architectural_explanation: str
    exact_answer_files: dict[str, str]
    initial_broken_files: dict[str, str] = Field(default_factory=dict)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _compute_deduplication_hash(exact_answer_files: dict[str, str]) -> str:
    """Compute a normalized SHA-256 hash across all answer files for exact/near-duplicate filtering."""
    h = hashlib.sha256()
    for rel_path in sorted(exact_answer_files):
        normalized_lines = [
            re.sub(r"\s+", " ", line.strip())
            for line in exact_answer_files[rel_path].splitlines()
            if line.strip()
        ]
        h.update(rel_path.encode("utf-8"))
        h.update(b"\x00")
        h.update("\n".join(normalized_lines).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


def stitch_chatml_messages(
    developer_prompt: str,
    architectural_explanation: str,
    exact_answer_files: dict[str, str],
    initial_broken_files: dict[str, str] | None = None,
) -> list[dict[str, str]]:
    """Stitch the exact ground-truth code blocks into the assistant's ChatML response.

    The model never re-types or summarizes code; the exact verified files from
    `exact_answer_files` are injected verbatim into fenced blocks.
    """
    user_text = developer_prompt.strip()
    if initial_broken_files:
        broken_blocks: list[str] = []
        for fname, content in initial_broken_files.items():
            lang = "python" if fname.endswith(".fam") else ("javascript" if fname.endswith(".js") else "c")
            broken_blocks.append(f"### Initial Broken `{fname}`\n```{lang}\n{content.rstrip()}\n```")
        user_text = f"{user_text}\n\n" + "\n\n".join(broken_blocks)

    code_blocks: list[str] = []
    for fname, content in exact_answer_files.items():
        if fname.endswith(".fam"):
            lang = "python"
        elif fname.endswith(".js"):
            lang = "javascript"
        else:
            lang = "c"
        code_blocks.append(f"### `{fname}`\n```{lang}\n{content.rstrip()}\n```")

    assistant_text = f"{architectural_explanation.strip()}\n\n" + "\n\n".join(code_blocks)
    return [
        {
            "role": "system",
            "content": (
                "You are FlipperDev, an expert embedded C and JavaScript assistant for Flipper Zero "
                "(Momentum Firmware SDK v87.1 on STM32WB55). Always emit complete, non-truncated source "
                "files using only exported SDK symbols and symmetric resource teardown."
            ),
        },
        {"role": "user", "content": user_text},
        {"role": "assistant", "content": assistant_text},
    ]


def load_corpus_manifest_index(manifest_path: Path = DEFAULT_MANIFEST_PATH) -> dict[str, dict[str, Any]]:
    """Load `data/corpus/manifest.jsonl` indexed by `source_path`."""
    index: dict[str, dict[str, Any]] = {}
    with manifest_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            index[str(row["source_path"])] = row
    return index


def detect_truncation_markers(text: str) -> list[str]:
    """Return matching truncation patterns found in `text`."""
    hits: list[str] = []
    for pat in TRUNCATION_PATTERNS:
        m = pat.search(text)
        if m:
            hits.append(m.group(0))
    return hits


def build_curated_dry_run_seeds(
    manifest_index: dict[str, dict[str, Any]],
) -> list[RawCandidateSeed]:
    """Construct the 12 curated Milestone 5 dry-run candidates (7 accepted + 5 rejected)."""
    pin = load_firmware_pin()
    mom_root = pin.momentum.resolve_path(PROJECT_ROOT)
    expected_commit = pin.momentum.git_commit

    def _ground_from_manifest(paths: list[str]) -> tuple[dict[str, str], dict[str, str], str]:
        blobs: dict[str, str] = {}
        shas: dict[str, str] = {}
        licenses: set[str] = set()
        for sp in paths:
            rec = manifest_index[sp]
            blobs[sp] = str(rec["git_blob_sha"])
            shas[sp] = str(rec["sha256"])
            licenses.add(str(rec["license"]))
        lic = sorted(licenses)[0] if len(licenses) == 1 else "/".join(sorted(licenses))
        return blobs, shas, lic

    def _read_momentum_file(rel_path: str) -> str:
        return (mom_root / rel_path).read_text(encoding="utf-8")

    seeds: list[RawCandidateSeed] = []

    # -----------------------------------------------------------------------
    # ACCEPTED 1 (Bucket A — Native C App): 1-Wire Thermometer (`example_thermo`)
    # -----------------------------------------------------------------------
    acc01_paths = [
        "applications/examples/example_thermo/application.fam",
        "applications/examples/example_thermo/example_thermo.c",
        "applications/examples/example_thermo/README.md",
    ]
    acc01_blobs, acc01_shas, acc01_lic = _ground_from_manifest(acc01_paths)
    # Remove external PNG icon reference so standalone ufbt workspace builds without binary asset dependency
    acc01_fam = _read_momentum_file("applications/examples/example_thermo/application.fam").replace(
        '    fap_icon="example_thermo_10px.png",\n', ""
    )
    acc01_c = _read_momentum_file("applications/examples/example_thermo/example_thermo.c")
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_01_bucket_a_thermo_app",
            bucket="A",
            task_category="native_app_synthesis",
            task_family="train_family_onewire_thermo_app",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc01_paths,
            git_commit=expected_commit,
            git_blob_shas=acc01_blobs,
            sha256_hashes=acc01_shas,
            license=acc01_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Write a complete external Flipper Zero 1-Wire DS18B20 thermometer application (`application.fam` "
                "and `example_thermo.c`) targeting Momentum Firmware SDK v87.1. Use a background `FuriThread` "
                "signaled via `furi_thread_flags_set` / `furi_thread_flags_wait`, a `ViewPort` + `FuriMessageQueue` "
                "for GUI rendering and Back-key exit, `OneWireHost` inside critical sections, and `RECORD_POWER` "
                "for OTG power management, releasing all records and allocations cleanly on exit."
            ),
            architectural_explanation=(
                "This application separates periodic 1-Wire bus polling from the GUI event loop:\n"
                "1. `example_thermo_context_alloc` allocates a `ViewPort`, an 8-element `FuriMessageQueue`, a "
                "1024-byte `FuriThread`, a `OneWireHost` on `gpio_ibutton`, and opens `RECORD_GUI` and `RECORD_POWER`.\n"
                "2. `example_thermo_reader_thread_callback` issues DS18B20 Convert (`0x44`) and Read Scratchpad (`0xBE`) "
                "commands inside `FURI_CRITICAL_ENTER()` / `FURI_CRITICAL_EXIT()` blocks, verifies `maxim_crc8`, "
                "and waits on `furi_thread_flags_wait(ReaderThreadFlagExit, FuriFlagWaitAny, 1000UL)`.\n"
                "3. `example_thermo_context_free` disables and removes the `ViewPort`, frees the `OneWireHost`, "
                "`FuriThread`, `FuriMessageQueue`, and `ViewPort`, and closes `RECORD_GUI` and `RECORD_POWER`."
            ),
            exact_answer_files={
                "application.fam": acc01_fam,
                "example_thermo.c": acc01_c,
            },
        )
    )

    # -----------------------------------------------------------------------
    # ACCEPTED 2 (Bucket A — Native C App): ViewHolder + TextBox (`example_view_holder`)
    # -----------------------------------------------------------------------
    acc02_paths = [
        "applications/examples/example_view_holder/application.fam",
        "applications/examples/example_view_holder/example_view_holder.c",
    ]
    acc02_blobs, acc02_shas, acc02_lic = _ground_from_manifest(acc02_paths)
    acc02_fam = _read_momentum_file("applications/examples/example_view_holder/application.fam")
    acc02_c = _read_momentum_file("applications/examples/example_view_holder/example_view_holder.c")
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_02_bucket_a_view_holder_app",
            bucket="A",
            task_category="native_app_synthesis",
            task_family="train_family_view_holder_textbox_app",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc02_paths,
            git_commit=expected_commit,
            git_blob_shas=acc02_blobs,
            sha256_hashes=acc02_shas,
            license=acc02_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Create an external Flipper Zero application (`application.fam` and `example_view_holder.c`) "
                "with `appid=\"example_view_holder\"` and `entry_point=\"example_view_holder_app\"` that adapts "
                "a `TextBox` module (`text_box_alloc`, `text_box_set_text`, `text_box_get_view`) onto `RECORD_GUI` "
                "using `ViewHolder` (`view_holder_alloc`, `view_holder_attach_to_gui`, `view_holder_set_view`, "
                "`view_holder_set_back_callback`) and blocks until Back is pressed via `FuriApiLock`."
            ),
            architectural_explanation=(
                "`ViewHolder` bridges single-`View` GUI modules such as `TextBox` directly to `Gui` without "
                "requiring a full `ViewDispatcher` scene graph:\n"
                "1. Open `RECORD_GUI`, allocate a `TextBox*` via `text_box_alloc()`, and populate its text.\n"
                "2. Allocate a `ViewHolder*` via `view_holder_alloc()`, attach it to `gui`, and bind `text_box_get_view(text_box)`.\n"
                "3. Block on `api_lock_alloc_locked()` / `api_lock_wait_unlock_and_free(exit_lock)` until the Back "
                "callback unlocks `exit_lock`, then detach the view (`view_holder_set_view(view_holder, NULL)`) "
                "before calling `view_holder_free`, `text_box_free`, and `furi_record_close(RECORD_GUI)`."
            ),
            exact_answer_files={
                "application.fam": acc02_fam,
                "example_view_holder.c": acc02_c,
            },
        )
    )

    # -----------------------------------------------------------------------
    # ACCEPTED 3 (Bucket A — Compiler-Error Repair): EventLoop Timer (`example_event_loop_timer`)
    # -----------------------------------------------------------------------
    acc03_paths = [
        "applications/examples/example_event_loop/application.fam",
        "applications/examples/example_event_loop/example_event_loop_timer.c",
    ]
    acc03_blobs, acc03_shas, acc03_lic = _ground_from_manifest(acc03_paths)
    acc03_fam = (
        "App(\n"
        '    appid="example_event_loop_timer",\n'
        '    name="Example: Event Loop Timer",\n'
        "    apptype=FlipperAppType.EXTERNAL,\n"
        '    sources=["example_event_loop_timer.c"],\n'
        '    entry_point="example_event_loop_timer_app",\n'
        '    fap_category="Examples",\n'
        ")\n"
    )
    acc03_repaired_c = _read_momentum_file(
        "applications/examples/example_event_loop/example_event_loop_timer.c"
    )
    acc03_broken_c = acc03_repaired_c.replace(
        "    app->timer = furi_event_loop_timer_alloc(\n"
        "        app->event_loop, event_loop_timer_callback, FuriEventLoopTimerTypePeriodic, app);",
        "    // Broken call: missing FuriEventLoopTimerTypePeriodic and context arguments\n"
        "    app->timer = furi_event_loop_timer_alloc(app->event_loop, event_loop_timer_callback);",
    ).replace(
        "    furi_event_loop_timer_start(app->timer, COUNTDOWN_INTERVAL_MS);",
        "    // Broken call: extra boolean argument not in Momentum SDK signature\n"
        "    furi_event_loop_timer_start(app->timer, COUNTDOWN_INTERVAL_MS, true);",
    )
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_03_bucket_a_event_loop_timer_repair",
            bucket="A",
            task_category="compiler_error_repair",
            task_family="train_family_event_loop_timer_repair",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc03_paths,
            git_commit=expected_commit,
            git_blob_shas=acc03_blobs,
            sha256_hashes=acc03_shas,
            license=acc03_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Repair the compiler errors in `example_event_loop_timer.c` so it builds cleanly with `ufbt` "
                "against Momentum Firmware SDK v87.1. Specifically, fix the argument signatures for "
                "`furi_event_loop_timer_alloc` and `furi_event_loop_timer_start`, and ensure `furi_event_loop_timer_free` "
                "runs before `furi_event_loop_free`."
            ),
            architectural_explanation=(
                "The initial code fails GCC compilation due to two arity mismatches against `<furi.h>` (`event_loop_timer.h`):\n"
                "1. `furi_event_loop_timer_alloc` requires 4 arguments: `(FuriEventLoop* instance, FuriEventLoopTimerCallback callback, "
                "FuriEventLoopTimerType type, void* context)`. Passing `FuriEventLoopTimerTypePeriodic` and `app` resolves the error.\n"
                "2. `furi_event_loop_timer_start` takes 2 arguments `(FuriEventLoopTimer* instance, uint32_t interval)`.\n"
                "3. During teardown, `furi_event_loop_timer_free(app->timer)` must be called prior to `furi_event_loop_free(app->event_loop)`."
            ),
            exact_answer_files={
                "application.fam": acc03_fam,
                "example_event_loop_timer.c": acc03_repaired_c,
            },
            initial_broken_files={
                "application.fam": acc03_fam,
                "example_event_loop_timer.c": acc03_broken_c,
            },
        )
    )

    # -----------------------------------------------------------------------
    # ACCEPTED 4 (Bucket B — Furi OS API): `FuriMutex` (`furi/core/mutex.h` + `mutex.c`)
    # -----------------------------------------------------------------------
    acc04_paths = [
        "furi/core/mutex.h",
        "furi/core/mutex.c",
        "applications/examples/example_event_loop/example_event_loop_mutex.c",
    ]
    acc04_blobs, acc04_shas, acc04_lic = _ground_from_manifest(acc04_paths)
    acc04_fam = (
        "App(\n"
        '    appid="furi_mutex_verify",\n'
        '    name="FuriMutex API Verify",\n'
        "    apptype=FlipperAppType.EXTERNAL,\n"
        '    entry_point="furi_mutex_verify_app",\n'
        "    stack_size=1024,\n"
        '    fap_category="Examples",\n'
        ")\n"
    )
    acc04_c = (
        "#include <furi.h>\n\n"
        "int32_t furi_mutex_verify_app(void* p) {\n"
        "    UNUSED(p);\n"
        "    FuriMutex* mutex = furi_mutex_alloc(FuriMutexTypeNormal);\n"
        "    furi_check(mutex != NULL);\n\n"
        "    FuriStatus acq_status = furi_mutex_acquire(mutex, FuriWaitForever);\n"
        "    furi_check(acq_status == FuriStatusOk);\n\n"
        "    FuriThreadId owner = furi_mutex_get_owner(mutex);\n"
        "    furi_check(owner == furi_thread_get_current_id());\n\n"
        "    FuriStatus rel_status = furi_mutex_release(mutex);\n"
        "    furi_check(rel_status == FuriStatusOk);\n\n"
        "    furi_mutex_free(mutex);\n"
        "    return 0;\n"
        "}\n"
    )
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_04_bucket_b_furi_mutex_api",
            bucket="B",
            task_category="furi_hal_api_usage",
            task_family="train_family_furi_mutex_synchronization",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc04_paths,
            git_commit=expected_commit,
            git_blob_shas=acc04_blobs,
            sha256_hashes=acc04_shas,
            license=acc04_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Provide a compilable Flipper Zero C example (`application.fam` and `furi_mutex_verify.c`) "
                "demonstrating the exact `FuriMutex` RTOS synchronization API from `furi/core/mutex.h`: "
                "`furi_mutex_alloc(FuriMutexTypeNormal)`, `furi_mutex_acquire`, `furi_mutex_get_owner`, "
                "`furi_mutex_release`, and `furi_mutex_free`."
            ),
            architectural_explanation=(
                "In Momentum Firmware (`furi/core/mutex.h` / `furi/core/mutex.c`), `FuriMutex` wraps a static "
                "FreeRTOS semaphore (`StaticSemaphore_t`) and an `FuriEventLoopLink`:\n"
                "- `furi_mutex_alloc(FuriMutexType type)` accepts `FuriMutexTypeNormal` or `FuriMutexTypeRecursive` "
                "(cannot be called from ISR context).\n"
                "- `furi_mutex_acquire(FuriMutex* instance, uint32_t timeout)` and `furi_mutex_release(FuriMutex* instance)` "
                "return `FuriStatus` (`FuriStatusOk` on success) and notify any attached `FuriEventLoop`.\n"
                "- `furi_mutex_get_owner(FuriMutex* instance)` returns the owning `FuriThreadId`.\n"
                "- `furi_mutex_free(FuriMutex* instance)` deletes the underlying semaphore and frees the allocation."
            ),
            exact_answer_files={
                "application.fam": acc04_fam,
                "furi_mutex_verify.c": acc04_c,
            },
        )
    )

    # -----------------------------------------------------------------------
    # ACCEPTED 5 (Bucket B — STM32WB55 HAL API): `furi_hal_random` (`furi_hal_random.h` + `.c`)
    # -----------------------------------------------------------------------
    acc05_paths = [
        "targets/furi_hal_include/furi_hal_random.h",
        "targets/f7/furi_hal/furi_hal_random.c",
    ]
    acc05_blobs, acc05_shas, acc05_lic = _ground_from_manifest(acc05_paths)
    acc05_fam = (
        "App(\n"
        '    appid="furi_hal_random_verify",\n'
        '    name="FuriHalRandom API Verify",\n'
        "    apptype=FlipperAppType.EXTERNAL,\n"
        '    entry_point="furi_hal_random_verify_app",\n'
        "    stack_size=1024,\n"
        '    fap_category="Examples",\n'
        ")\n"
    )
    acc05_c = (
        "#include <furi.h>\n"
        "#include <furi_hal_random.h>\n\n"
        "int32_t furi_hal_random_verify_app(void* p) {\n"
        "    UNUSED(p);\n"
        "    uint32_t random_word = furi_hal_random_get();\n"
        "    uint8_t random_bytes[16] = {0};\n"
        "    furi_hal_random_fill_buf(random_bytes, sizeof(random_bytes));\n\n"
        "    if(random_word <= FURI_HAL_RANDOM_MAX) {\n"
        "        random_bytes[0] ^= (uint8_t)(random_word & 0xFFU);\n"
        "    }\n"
        "    return 0;\n"
        "}\n"
    )
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_05_bucket_b_furi_hal_random_api",
            bucket="B",
            task_category="furi_hal_api_usage",
            task_family="train_family_furi_hal_random_rng",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc05_paths,
            git_commit=expected_commit,
            git_blob_shas=acc05_blobs,
            sha256_hashes=acc05_shas,
            license=acc05_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Write a compilable Flipper Zero C verification app (`application.fam` and `furi_hal_random_verify.c`) "
                "using the STM32WB55 hardware RNG HAL (`<furi_hal_random.h>`): `furi_hal_random_get()`, "
                "`furi_hal_random_fill_buf(uint8_t* buf, uint32_t len)`, and `FURI_HAL_RANDOM_MAX`."
            ),
            architectural_explanation=(
                "In `targets/f7/furi_hal/furi_hal_random.c` and `targets/furi_hal_include/furi_hal_random.h`, "
                "the STM32WB55 hardware true random number generator (`RNG` peripheral guarded by hardware "
                "semaphore `CFG_HW_RNG_SEMID`) exposes two exported functions for external applications:\n"
                "- `uint32_t furi_hal_random_get(void)`: Acquires `CFG_HW_RNG_SEMID`, enables `RNG`, handles "
                "clock/seed error flags (`CECS`/`SECS`) per RM0434, and returns a 32-bit value up to `FURI_HAL_RANDOM_MAX` (`0xFFFFFFFFU`).\n"
                "- `void furi_hal_random_fill_buf(uint8_t* buf, uint32_t len)`: Fills an arbitrary byte buffer in 4-byte chunks."
            ),
            exact_answer_files={
                "application.fam": acc05_fam,
                "furi_hal_random_verify.c": acc05_c,
            },
        )
    )

    # -----------------------------------------------------------------------
    # ACCEPTED 6 (Bucket C — Sub-GHz Protocol): Princeton (`lib/subghz/protocols/princeton.*`)
    # -----------------------------------------------------------------------
    acc06_paths = [
        "lib/subghz/protocols/princeton.h",
        "lib/subghz/protocols/princeton.c",
        "lib/subghz/receiver.h",
        "lib/subghz/environment.h",
        "lib/subghz/subghz_protocol_registry.h",
    ]
    acc06_blobs, acc06_shas, acc06_lic = _ground_from_manifest(acc06_paths)
    acc06_fam = (
        "App(\n"
        '    appid="subghz_princeton_verify",\n'
        '    name="SubGhz Princeton Verify",\n'
        "    apptype=FlipperAppType.EXTERNAL,\n"
        '    entry_point="subghz_princeton_verify_app",\n'
        "    stack_size=2048,\n"
        '    fap_category="Sub-GHz",\n'
        ")\n"
    )
    acc06_c = (
        "#include <furi.h>\n"
        "#include <lib/subghz/environment.h>\n"
        "#include <lib/subghz/receiver.h>\n"
        "#include <lib/subghz/subghz_protocol_registry.h>\n\n"
        '#define SUBGHZ_PROTOCOL_PRINCETON_NAME "Princeton"\n'
        "#define PRINCETON_TE_SHORT_US 390U\n"
        "#define PRINCETON_TE_LONG_US  1170U\n\n"
        "int32_t subghz_princeton_verify_app(void* p) {\n"
        "    UNUSED(p);\n"
        "    SubGhzEnvironment* environment = subghz_environment_alloc();\n"
        "    subghz_environment_set_protocol_registry(environment, &subghz_protocol_registry);\n\n"
        "    SubGhzReceiver* receiver = subghz_receiver_alloc_init(environment);\n"
        "    subghz_receiver_set_filter(receiver, SubGhzProtocolFlag_Decodable);\n\n"
        "    SubGhzProtocolDecoderBase* decoder =\n"
        "        subghz_receiver_search_decoder_base_by_name(receiver, SUBGHZ_PROTOCOL_PRINCETON_NAME);\n"
        "    furi_check(decoder != NULL);\n\n"
        "    subghz_receiver_decode(receiver, true, PRINCETON_TE_SHORT_US);\n"
        "    subghz_receiver_decode(receiver, false, PRINCETON_TE_LONG_US);\n"
        "    subghz_receiver_reset(receiver);\n\n"
        "    subghz_receiver_free(receiver);\n"
        "    subghz_environment_free(environment);\n"
        "    return 0;\n"
        "}\n"
    )
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_06_bucket_c_subghz_princeton",
            bucket="C",
            task_category="subghz_or_js_sdk",
            task_family="train_family_subghz_princeton_protocol",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc06_paths,
            git_commit=expected_commit,
            git_blob_shas=acc06_blobs,
            sha256_hashes=acc06_shas,
            license=acc06_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Show how an external Flipper Zero C application initializes `SubGhzEnvironment` and `SubGhzReceiver` "
                "with the exported `subghz_protocol_registry` to look up the Princeton 24-bit static Sub-GHz decoder "
                "(`\"Princeton\"`, `te_short = 390` us, `te_long = 1170` us from `lib/subghz/protocols/princeton.h` / `.c`), "
                "feed level/duration pairs via `subghz_receiver_decode`, and tear down the receiver and environment."
            ),
            architectural_explanation=(
                "In `lib/subghz/protocols/princeton.h` and `princeton.c`, the Princeton protocol is defined with "
                "`SUBGHZ_PROTOCOL_PRINCETON_NAME` (`\"Princeton\"`), `te_short = 390` us, `te_long = 1170` us, "
                "`te_delta = 300` us, and `min_count_bit_for_found = 24`. Because individual protocol headers are "
                "internal to the firmware build, external `.fap` applications access Princeton through the exported "
                "`subghz_protocol_registry` (`<lib/subghz/subghz_protocol_registry.h>`):\n"
                "1. Allocate `SubGhzEnvironment*` with `subghz_environment_alloc()` and bind `&subghz_protocol_registry` "
                "via `subghz_environment_set_protocol_registry()`.\n"
                "2. Initialize `SubGhzReceiver*` via `subghz_receiver_alloc_init(environment)`, resolve the Princeton "
                "decoder with `subghz_receiver_search_decoder_base_by_name(receiver, \"Princeton\")`, feed pulse durations "
                "with `subghz_receiver_decode`, and release both handles via `subghz_receiver_free` and `subghz_environment_free`."
            ),
            exact_answer_files={
                "application.fam": acc06_fam,
                "subghz_princeton_verify.c": acc06_c,
            },
        )
    )

    # -----------------------------------------------------------------------
    # ACCEPTED 7 (Bucket C — Flipper JS `mjs` SDK): `delay.js` + `notify.js`
    # -----------------------------------------------------------------------
    acc07_paths = [
        "applications/system/js_app/examples/apps/Scripts/Examples/delay.js",
        "applications/system/js_app/examples/apps/Scripts/Examples/notify.js",
        "documentation/js/js_builtin.md",
        "documentation/js/js_notification.md",
    ]
    acc07_blobs, acc07_shas, acc07_lic = _ground_from_manifest(acc07_paths)
    acc07_delay_js = _read_momentum_file(
        "applications/system/js_app/examples/apps/Scripts/Examples/delay.js"
    )
    acc07_notify_js = _read_momentum_file(
        "applications/system/js_app/examples/apps/Scripts/Examples/notify.js"
    )
    seeds.append(
        RawCandidateSeed(
            candidate_id="acc_07_bucket_c_js_sdk_notify_delay",
            bucket="C",
            task_category="subghz_or_js_sdk",
            task_family="train_family_js_sdk_builtin_delay_notify",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc07_paths,
            git_commit=expected_commit,
            git_blob_shas=acc07_blobs,
            sha256_hashes=acc07_shas,
            license=acc07_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Provide the official Flipper Zero JavaScript (`mjs`) SDK example scripts (`delay.js` and `notify.js`) "
                "demonstrating the built-in `print()`, `delay()`, and `require(\"notification\")` APIs (`notify.error()`, "
                "`notify.success()`, `notify.blink(\"red\", \"short\")`) documented in `documentation/js/js_builtin.md` "
                "and `documentation/js/js_notification.md`."
            ),
            architectural_explanation=(
                "Momentum Firmware's `js_app` executes JavaScript scripts via the embedded `mjs` engine:\n"
                "1. Built-in globals (`documentation/js/js_builtin.md`) provide `print(...)` for console output, "
                "`delay(ms)` for millisecond pauses, and `require(module_name)` to load native C-backed JS plugins.\n"
                "2. Loading `let notify = require(\"notification\")` (`documentation/js/js_notification.md`) exposes "
                "`notify.error()`, `notify.success()`, and `notify.blink(color, duration)`."
            ),
            exact_answer_files={
                "delay.js": acc07_delay_js,
                "notify.js": acc07_notify_js,
            },
        )
    )

    # -----------------------------------------------------------------------
    # REJECTED 1: Held-Out Task-Family & Path Contamination (`rej_01_eval_family_leak`)
    # -----------------------------------------------------------------------
    rej01_paths = [
        "applications/services/notification/notification.h",
        "applications/services/notification/notification_messages.h",
    ]
    rej01_blobs, rej01_shas, rej01_lic = _ground_from_manifest(rej01_paths)
    seeds.append(
        RawCandidateSeed(
            candidate_id="rej_01_eval_family_leak",
            bucket="A",
            task_category="native_app_synthesis",
            task_family="eval_family_notification_vibro_led",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=rej01_paths,
            git_commit=expected_commit,
            git_blob_shas=rej01_blobs,
            sha256_hashes=rej01_shas,
            license=rej01_lic,
            pin_version=pin.pin_version,
            developer_prompt=(
                "Create a Flipper Zero notification vibro alert app using `RECORD_NOTIFICATION` and `sequence_single_vibro`."
            ),
            architectural_explanation=(
                "Opens `RECORD_NOTIFICATION` and sends `sequence_single_vibro` via `notification_message_block`."
            ),
            exact_answer_files={
                "application.fam": (
                    "App(\n"
                    '    appid="leak_vibro_app",\n'
                    '    name="Leak Vibro App",\n'
                    "    apptype=FlipperAppType.EXTERNAL,\n"
                    '    entry_point="leak_vibro_app",\n'
                    "    stack_size=1024,\n"
                    '    requires=["gui", "notification"],\n'
                    ")\n"
                ),
                "leak_vibro_app.c": (
                    "#include <furi.h>\n"
                    "#include <notification/notification.h>\n"
                    "#include <notification/notification_messages.h>\n\n"
                    "int32_t leak_vibro_app(void* p) {\n"
                    "    UNUSED(p);\n"
                    "    NotificationApp* n = furi_record_open(RECORD_NOTIFICATION);\n"
                    "    notification_message_block(n, &sequence_single_vibro);\n"
                    "    furi_record_close(RECORD_NOTIFICATION);\n"
                    "    return 0;\n"
                    "}\n"
                ),
            },
        )
    )

    # -----------------------------------------------------------------------
    # REJECTED 2: Code Truncation Marker (`rej_02_truncated_code`)
    # -----------------------------------------------------------------------
    seeds.append(
        RawCandidateSeed(
            candidate_id="rej_02_truncated_code",
            bucket="A",
            task_category="native_app_synthesis",
            task_family="train_family_truncated_example",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc02_paths,
            git_commit=expected_commit,
            git_blob_shas=acc02_blobs,
            sha256_hashes=acc02_shas,
            license=acc02_lic,
            pin_version=pin.pin_version,
            developer_prompt="Write a Flipper Zero ViewHolder application.",
            architectural_explanation="Below is the abbreviated implementation.",
            exact_answer_files={
                "application.fam": acc02_fam,
                "example_view_holder.c": (
                    "#include <gui/gui.h>\n"
                    "#include <gui/view_holder.h>\n\n"
                    "int32_t example_view_holder_app(void* arg) {\n"
                    "    UNUSED(arg);\n"
                    "    // ... rest of implementation\n"
                    "    return 0;\n"
                    "}\n"
                ),
            },
        )
    )

    # -----------------------------------------------------------------------
    # REJECTED 3: Private SDK Symbol `storage_dir_rewind` (`rej_03_private_sdk_api`)
    # -----------------------------------------------------------------------
    rej03_paths = [
        "applications/examples/example_view_holder/application.fam",
    ]
    rej03_blobs, rej03_shas, rej03_lic = _ground_from_manifest(rej03_paths)
    seeds.append(
        RawCandidateSeed(
            candidate_id="rej_03_private_sdk_api",
            bucket="B",
            task_category="furi_hal_api_usage",
            task_family="train_family_private_storage_api",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=rej03_paths,
            git_commit=expected_commit,
            git_blob_shas=rej03_blobs,
            sha256_hashes=rej03_shas,
            license=rej03_lic,
            pin_version=pin.pin_version,
            developer_prompt="Write a Flipper Zero app that rewinds an open directory handle.",
            architectural_explanation="Calls `storage_dir_rewind(dir)` on the directory handle.",
            exact_answer_files={
                "application.fam": (
                    "App(\n"
                    '    appid="private_api_demo",\n'
                    '    name="Private API Demo",\n'
                    "    apptype=FlipperAppType.EXTERNAL,\n"
                    '    entry_point="private_api_demo_app",\n'
                    "    stack_size=1024,\n"
                    '    requires=["storage"],\n'
                    ")\n"
                ),
                "private_api_demo.c": (
                    "#include <furi.h>\n"
                    "#include <storage/storage.h>\n\n"
                    "int32_t private_api_demo_app(void* p) {\n"
                    "    UNUSED(p);\n"
                    "    Storage* storage = furi_record_open(RECORD_STORAGE);\n"
                    "    File* dir = storage_file_alloc(storage);\n"
                    "    storage_dir_rewind(dir);\n"
                    "    storage_file_free(dir);\n"
                    "    furi_record_close(RECORD_STORAGE);\n"
                    "    return 0;\n"
                    "}\n"
                ),
            },
        )
    )

    # -----------------------------------------------------------------------
    # REJECTED 4: Resource Leak & Draw-Callback Delay (`rej_04_resource_leak_and_draw_delay`)
    # -----------------------------------------------------------------------
    seeds.append(
        RawCandidateSeed(
            candidate_id="rej_04_resource_leak_and_draw_delay",
            bucket="A",
            task_category="native_app_synthesis",
            task_family="train_family_buggy_draw_delay_and_leak",
            origin_type="pinned_corpus",
            source_repo="Momentum-Firmware",
            repo_key="momentum",
            source_paths=acc02_paths,
            git_commit=expected_commit,
            git_blob_shas=acc02_blobs,
            sha256_hashes=acc02_shas,
            license=acc02_lic,
            pin_version=pin.pin_version,
            developer_prompt="Write a Flipper Zero ViewPort app that renders a status label.",
            architectural_explanation="Renders a status label in a ViewPort callback.",
            exact_answer_files={
                "application.fam": (
                    "App(\n"
                    '    appid="buggy_lifecycle_app",\n'
                    '    name="Buggy Lifecycle App",\n'
                    "    apptype=FlipperAppType.EXTERNAL,\n"
                    '    entry_point="buggy_lifecycle_app",\n'
                    "    stack_size=1024,\n"
                    '    requires=["gui"],\n'
                    ")\n"
                ),
                "buggy_lifecycle_app.c": (
                    "#include <furi.h>\n"
                    "#include <gui/gui.h>\n\n"
                    "static void buggy_draw_cb(Canvas* canvas, void* ctx) {\n"
                    "    UNUSED(ctx);\n"
                    "    canvas_clear(canvas);\n"
                    '    canvas_draw_str(canvas, 4, 20, "Freezing GUI thread");\n'
                    "    furi_delay_ms(100);\n"
                    "}\n\n"
                    "int32_t buggy_lifecycle_app(void* p) {\n"
                    "    UNUSED(p);\n"
                    "    Gui* gui = furi_record_open(RECORD_GUI);\n"
                    "    ViewPort* vp = view_port_alloc();\n"
                    "    view_port_draw_callback_set(vp, buggy_draw_cb, NULL);\n"
                    "    gui_add_view_port(gui, vp, GuiLayerFullscreen);\n"
                    "    gui_remove_view_port(gui, vp);\n"
                    "    view_port_free(vp);\n"
                    "    // Omits furi_record_close(RECORD_GUI)\n"
                    "    return 0;\n"
                    "}\n"
                ),
            },
        )
    )

    # -----------------------------------------------------------------------
    # REJECTED 5: Unverified External Discovery Lead & Unapproved License (`rej_05_unverified_online_lead`)
    # -----------------------------------------------------------------------
    seeds.append(
        RawCandidateSeed(
            candidate_id="rej_05_unverified_online_lead",
            bucket="C",
            task_category="subghz_or_js_sdk",
            task_family="train_family_unpinned_external_script",
            origin_type="external_discovery_lead",
            source_repo="https://github.com/example-unpinned/flipper-scripts",
            repo_key="external_unpinned",
            source_paths=["scripts/unverified_beacon.js"],
            git_commit="HEAD_UNPINNED",
            git_blob_shas={"scripts/unverified_beacon.js": "0000000000000000000000000000000000000000"},
            sha256_hashes={"scripts/unverified_beacon.js": _sha256_text('print("unverified");\n')},
            license="UNLICENSED",
            pin_version=0,
            developer_prompt="Write a custom JS script from a community repository.",
            architectural_explanation="Uses an unverified external script.",
            exact_answer_files={
                "unverified_beacon.js": 'print("unverified external script");\n',
            },
        )
    )

    return seeds


def verify_and_build_candidate_record(
    seed: RawCandidateSeed,
    manifest_index: dict[str, dict[str, Any]],
    oracle: SdkSymbolOracle,
    seen_dedup_hashes: set[str],
) -> PilotCandidateRecord:
    """Run all 7 Milestone 5 verification gates on a `RawCandidateSeed` and return a `PilotCandidateRecord`."""
    pin = load_firmware_pin()
    mom_root = pin.momentum.resolve_path(PROJECT_ROOT)
    expected_commit = pin.momentum.git_commit

    rejection_reasons: list[str] = []

    # 1. Origin & Pinned Provenance Verification
    provenance_ok = True
    if seed.origin_type != "pinned_corpus":
        provenance_ok = False
        rejection_reasons.append(
            f"UNVERIFIED_EXTERNAL_DISCOVERY_LEAD: origin_type={seed.origin_type!r} is not allowed directly in training data"
        )

    if (
        seed.source_repo != "Momentum-Firmware"
        or seed.repo_key != "momentum"
        or seed.git_commit != expected_commit
        or seed.pin_version != pin.pin_version
        or not seed.source_paths
    ):
        provenance_ok = False
        rejection_reasons.append(
            f"PROVENANCE_VERIFICATION_FAILED: repo/commit mismatch ({seed.source_repo}@{seed.git_commit})"
        )
    else:
        for sp in seed.source_paths:
            rec = manifest_index.get(sp)
            disk_file = mom_root / sp
            if rec is None or not disk_file.is_file():
                provenance_ok = False
                rejection_reasons.append(
                    f"PROVENANCE_VERIFICATION_FAILED: source_path={sp!r} missing from manifest or disk"
                )
                continue
            disk_sha256 = hashlib.sha256(disk_file.read_bytes()).hexdigest()
            if (
                seed.git_blob_shas.get(sp) != rec["git_blob_sha"]
                or seed.sha256_hashes.get(sp) != rec["sha256"]
                or disk_sha256 != rec["sha256"]
            ):
                provenance_ok = False
                rejection_reasons.append(
                    f"PROVENANCE_VERIFICATION_FAILED: blob/sha256 mismatch on {sp!r}"
                )

    # 2. License Verification
    license_ok = seed.license in APPROVED_LICENSES
    if provenance_ok:
        for sp in seed.source_paths:
            rec_lic = str(manifest_index[sp]["license"])
            if rec_lic not in APPROVED_LICENSES or rec_lic != seed.license:
                license_ok = False
    if not license_ok:
        rejection_reasons.append(
            f"UNAPPROVED_LICENSE: license={seed.license!r} does not match manifest or approved allowlist {sorted(APPROVED_LICENSES)}"
        )

    # 3. Extract C callees & non-comment identifiers, and run SDK API Compatibility Oracle
    c_files_text = "\n".join(
        content for fname, content in seed.exact_answer_files.items() if fname.endswith((".c", ".h"))
    )
    if c_files_text.strip():
        api_audit = oracle.audit_c_code_api_calls(c_files_text)
        unavailable_apis = list(api_audit["unavailable_api_calls"])
        private_apis = list(api_audit["private_sdk_calls"])
        hallucinated_apis = list(api_audit["hallucinated_sdk_calls"])
        all_c_idents = extract_non_comment_c_identifiers(c_files_text)
        referenced_symbols = sorted(
            set(api_audit["exported_sdk_calls"]) | set(unavailable_apis) | all_c_idents
        )
    else:
        unavailable_apis = []
        private_apis = []
        hallucinated_apis = []
        referenced_symbols = []

    api_compat_clean = len(unavailable_apis) == 0
    if private_apis:
        rejection_reasons.append(
            f"PRIVATE_SDK_API_USED: private unexported SDK symbols called: {private_apis}"
        )
    if hallucinated_apis:
        rejection_reasons.append(
            f"HALLUCINATED_SDK_API_USED: nonexistent SDK symbols called: {hallucinated_apis}"
        )

    # 4. Held-Out Task-Family Contamination Check
    family_clean, fam_reasons = check_candidate_against_held_out_families(
        task_family=seed.task_family,
        source_paths=seed.source_paths,
        referenced_symbols=referenced_symbols,
    )
    if not family_clean:
        rejection_reasons.extend(fam_reasons)

    # 5. Stitch ChatML & Check Anti-Truncation Gate
    chatml_messages = stitch_chatml_messages(
        developer_prompt=seed.developer_prompt,
        architectural_explanation=seed.architectural_explanation,
        exact_answer_files=seed.exact_answer_files,
        initial_broken_files=seed.initial_broken_files or None,
    )
    all_code_and_assistant = "\n".join(seed.exact_answer_files.values()) + "\n" + chatml_messages[-1]["content"]
    truncation_hits = detect_truncation_markers(all_code_and_assistant)
    truncation_clean = len(truncation_hits) == 0
    if not truncation_clean:
        rejection_reasons.append(
            f"CODE_TRUNCATION_MARKER_DETECTED: found truncation patterns {truncation_hits}"
        )

    # 6. `application.fam` AST Parse + Isolated `ufbt` Compilation + Resource Diagnostics
    has_c_files = any(fname.endswith(".c") for fname in seed.exact_answer_files)
    has_c_or_fam = any(
        fname.endswith((".c", ".fam")) for fname in seed.exact_answer_files
    )
    ufbt_build_ran = False
    ufbt_build_succeeded = True
    fap_artifacts: list[dict[str, Any]] = []
    compiler_error_count = 0
    resource_diagnostics_passed = True
    resource_finding_count = 0
    initial_broken_state_verified = True
    initial_broken_error_count = 0

    if has_c_files and "application.fam" not in seed.exact_answer_files:
        ufbt_build_succeeded = False
        rejection_reasons.append(
            "FAM_MANIFEST_MISSING: C/FAP candidate is missing required application.fam"
        )

    if "application.fam" in seed.exact_answer_files:
        try:
            parsed_manifests = parse_fam_source(
                seed.exact_answer_files["application.fam"], "application.fam"
            )
            if not parsed_manifests:
                ufbt_build_succeeded = False
                rejection_reasons.append("FAM_MANIFEST_INVALID: zero App() entries in application.fam")
        except FamParseError as exc:
            ufbt_build_succeeded = False
            rejection_reasons.append(f"FAM_MANIFEST_INVALID: {exc}")

    # Only run `ufbt` on candidates that have complete non-truncated C + `.fam` files
    if has_c_or_fam and "application.fam" in seed.exact_answer_files and truncation_clean:
        with tempfile.TemporaryDirectory(prefix=f"flipperdev_m5_{seed.candidate_id}_") as tmp_dir:
            ws = Path(tmp_dir)
            for fname, content in seed.exact_answer_files.items():
                target = ws / fname
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")

            build_res = run_isolated_ufbt_build(ws)
            ufbt_build_ran = True
            ufbt_build_succeeded = bool(build_res["success"])
            fap_artifacts = list(build_res["fap_artifacts"])
            compiler_error_count = int(build_res["error_count"])
            if not ufbt_build_succeeded:
                rejection_reasons.append(
                    f"UFBT_BUILD_FAILED: returncode={build_res['returncode']}, error_count={compiler_error_count}"
                )

            diag_report = analyze_workspace_resources(ws)
            resource_diagnostics_passed = bool(diag_report.passed_under_assumptions) and (
                len(diag_report.findings) == 0
            )
            resource_finding_count = len(diag_report.findings)
            if not resource_diagnostics_passed:
                rule_ids = sorted({f.rule_id for f in diag_report.findings})
                rejection_reasons.append(
                    f"RESOURCE_LIFECYCLE_ERROR: {resource_finding_count} finding(s) across rules {rule_ids}"
                )

        if seed.task_category == "compiler_error_repair":
            if not seed.initial_broken_files:
                initial_broken_state_verified = False
                rejection_reasons.append(
                    "REPAIR_INITIAL_STATE_INVALID: compiler_error_repair candidate missing initial_broken_files"
                )
            else:
                with tempfile.TemporaryDirectory(
                    prefix=f"flipperdev_m5_broken_{seed.candidate_id}_"
                ) as broken_dir:
                    bws = Path(broken_dir)
                    for fname, content in seed.initial_broken_files.items():
                        btarget = bws / fname
                        btarget.parent.mkdir(parents=True, exist_ok=True)
                        btarget.write_text(content, encoding="utf-8")
                    broken_res = run_isolated_ufbt_build(bws)
                    initial_broken_error_count = int(broken_res["error_count"])
                    initial_broken_state_verified = (not bool(broken_res["success"])) and (
                        initial_broken_error_count > 0
                    )
                    if not initial_broken_state_verified:
                        rejection_reasons.append(
                            "REPAIR_INITIAL_STATE_NOT_BROKEN: initial_broken_files unexpectedly succeeded ufbt build"
                        )

    # 7. Deduplication Gate
    dedup_hash = _compute_deduplication_hash(seed.exact_answer_files)
    duplicate_detected = dedup_hash in seen_dedup_hashes
    if duplicate_detected:
        rejection_reasons.append(f"DUPLICATE_CANDIDATE_HASH: deduplication_hash={dedup_hash}")
    else:
        seen_dedup_hashes.add(dedup_hash)

    verification = CandidateVerification(
        provenance_verified=provenance_ok,
        license_verified=license_ok,
        family_leakage_clean=family_clean,
        truncation_clean=truncation_clean,
        api_compatibility_clean=api_compat_clean,
        unavailable_api_calls=unavailable_apis,
        ufbt_build_ran=ufbt_build_ran,
        ufbt_build_succeeded=ufbt_build_succeeded,
        fap_artifacts=fap_artifacts,
        compiler_error_count=compiler_error_count,
        resource_diagnostics_passed=resource_diagnostics_passed,
        resource_finding_count=resource_finding_count,
        duplicate_detected=duplicate_detected,
        initial_broken_state_verified=initial_broken_state_verified,
        initial_broken_error_count=initial_broken_error_count,
    )

    accepted = len(rejection_reasons) == 0
    return PilotCandidateRecord(
        candidate_id=seed.candidate_id,
        bucket=seed.bucket,
        task_category=seed.task_category,
        task_family=seed.task_family,
        origin_type=seed.origin_type,
        source_repo=seed.source_repo,
        repo_key=seed.repo_key,
        source_paths=seed.source_paths,
        git_commit=seed.git_commit,
        git_blob_shas=seed.git_blob_shas,
        sha256_hashes=seed.sha256_hashes,
        license=seed.license,
        pin_version=seed.pin_version,
        developer_prompt=seed.developer_prompt,
        architectural_explanation=seed.architectural_explanation,
        exact_answer_files=seed.exact_answer_files,
        initial_broken_files=seed.initial_broken_files,
        chatml_messages=chatml_messages,
        deduplication_hash=dedup_hash,
        verification=verification,
        accepted=accepted,
        rejection_reasons=rejection_reasons,
    )


def run_pilot_dry_run_pipeline(
    out_dir: Path = DEFAULT_DRY_RUN_OUT_DIR,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> dict[str, Any]:
    """Execute the Milestone 5 curated dry-run batch and write JSONL + JSON artifacts."""
    pin = load_firmware_pin()
    manifest_index = load_corpus_manifest_index(manifest_path)
    oracle = SdkSymbolOracle()
    seeds = build_curated_dry_run_seeds(manifest_index)

    seen_hashes: set[str] = set()
    records: list[PilotCandidateRecord] = [
        verify_and_build_candidate_record(seed, manifest_index, oracle, seen_hashes)
        for seed in seeds
    ]

    accepted_records = [r for r in records if r.accepted]
    rejected_records = [r for r in records if not r.accepted]

    out_dir.mkdir(parents=True, exist_ok=True)
    candidates_path = out_dir / "candidates.jsonl"
    accepted_path = out_dir / "accepted.jsonl"
    rejected_path = out_dir / "rejected.jsonl"
    report_path = out_dir / "dry_run_report.json"

    with candidates_path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(r.model_dump_json() + "\n")

    with accepted_path.open("w", encoding="utf-8") as fh:
        for r in accepted_records:
            fh.write(r.model_dump_json() + "\n")

    with rejected_path.open("w", encoding="utf-8") as fh:
        for r in rejected_records:
            fh.write(r.model_dump_json() + "\n")

    accepted_by_bucket = dict(sorted(Counter(r.bucket for r in accepted_records).items()))
    accepted_by_category = dict(sorted(Counter(r.task_category for r in accepted_records).items()))
    rejection_reason_counts: Counter[str] = Counter()
    for r in rejected_records:
        for reason in r.rejection_reasons:
            code = reason.split(":", 1)[0].strip()
            rejection_reason_counts[code] += 1

    report: dict[str, Any] = {
        "milestone": "Milestone 5 — Pilot Dry-Run Pipeline",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "firmware_pin": {
            "pin_version": pin.pin_version,
            "momentum_commit": pin.momentum.git_commit,
            "sdk_api_version": pin.momentum.api_version,
        },
        "held_out_families_enforced": sorted(HELD_OUT_TASK_FAMILIES.keys()),
        "totals": {
            "total_candidates": len(records),
            "accepted_count": len(accepted_records),
            "rejected_count": len(rejected_records),
            "acceptance_rate": round(len(accepted_records) / max(len(records), 1), 4),
            "ufbt_compiled_accepted_count": sum(
                1 for r in accepted_records if r.verification.ufbt_build_ran and r.verification.ufbt_build_succeeded
            ),
        },
        "accepted_by_bucket": accepted_by_bucket,
        "accepted_by_task_category": accepted_by_category,
        "rejection_reason_breakdown": dict(sorted(rejection_reason_counts.items())),
        "accepted_candidates_summary": [
            {
                "candidate_id": r.candidate_id,
                "bucket": r.bucket,
                "task_category": r.task_category,
                "task_family": r.task_family,
                "source_paths": r.source_paths,
                "git_commit": r.git_commit,
                "license": r.license,
                "ufbt_build_ran": r.verification.ufbt_build_ran,
                "ufbt_build_succeeded": r.verification.ufbt_build_succeeded,
                "fap_artifacts": r.verification.fap_artifacts,
                "deduplication_hash": r.deduplication_hash,
            }
            for r in accepted_records
        ],
        "rejected_candidates_summary": [
            {
                "candidate_id": r.candidate_id,
                "bucket": r.bucket,
                "task_category": r.task_category,
                "task_family": r.task_family,
                "origin_type": r.origin_type,
                "rejection_reasons": r.rejection_reasons,
            }
            for r in rejected_records
        ],
    }

    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Run the Milestone 5 synthetic-data dry-run generator and verification suite."
    )
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_DRY_RUN_OUT_DIR)
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    args = ap.parse_args(argv)

    report = run_pilot_dry_run_pipeline(out_dir=args.out_dir, manifest_path=args.manifest)
    print(json.dumps(report["totals"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
