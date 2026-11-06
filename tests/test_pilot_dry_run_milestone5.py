"""Milestone 5 verification test suite for the synthetic-data dry-run pipeline.

Verifies:
1. All 4 dry-run artifacts (`candidates.jsonl`, `accepted.jsonl`, `rejected.jsonl`,
   `dry_run_report.json`) exist and validate against `PilotCandidateRecord`.
2. Exact 12-candidate dry-run split (7 accepted across Buckets A, B, C; 5 rejected).
3. Cryptographic provenance and license verification against `data/corpus/manifest.jsonl`
   and `Momentum-Firmware/` files on disk at commit `d3f89dfe2ef6b01839201598e9be1590cba80322`.
4. Held-out task-family blocklist enforcement (`HELD_OUT_TASK_FAMILIES`).
5. Anti-truncation gate and verbatim ground-truth code stitching into `chatml_messages`.
6. Executable `ufbt` compilation (`.fap` binary verification), `compiler_error_repair`
   broken-to-fixed verification, `SdkSymbolOracle` compatibility, and static resource-lifecycle
   diagnostics (`analyze_workspace_resources`).
7. Independent rejection gates across all 5 negative test candidates plus deduplication.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import pytest

pytestmark = [pytest.mark.corpus, pytest.mark.artifacts]

from flipperdev.config import PROJECT_ROOT, load_firmware_pin
from flipperdev.data_pipeline.pilot_dry_run import (
    DEFAULT_DRY_RUN_OUT_DIR,
    DEFAULT_MANIFEST_PATH,
    PilotCandidateRecord,
    build_curated_dry_run_seeds,
    detect_truncation_markers,
    load_corpus_manifest_index,
    verify_and_build_candidate_record,
)
from flipperdev.evaluation.held_out_benchmark import (
    SdkSymbolOracle,
    check_candidate_against_held_out_families,
)


def _load_jsonl_records(path: Path) -> list[PilotCandidateRecord]:
    assert path.is_file(), f"Missing dry-run artifact: {path}"
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [PilotCandidateRecord.model_validate_json(line) for line in lines]


def test_dry_run_artifacts_and_bucket_distribution() -> None:
    candidates = _load_jsonl_records(DEFAULT_DRY_RUN_OUT_DIR / "candidates.jsonl")
    accepted = _load_jsonl_records(DEFAULT_DRY_RUN_OUT_DIR / "accepted.jsonl")
    rejected = _load_jsonl_records(DEFAULT_DRY_RUN_OUT_DIR / "rejected.jsonl")
    report_path = DEFAULT_DRY_RUN_OUT_DIR / "dry_run_report.json"
    assert report_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))

    assert len(candidates) == 12
    assert len(accepted) == 7
    assert len(rejected) == 5
    assert report["totals"]["total_candidates"] == 12
    assert report["totals"]["accepted_count"] == 7
    assert report["totals"]["rejected_count"] == 5
    assert report["totals"]["ufbt_compiled_accepted_count"] == 6

    buckets = [r.bucket for r in accepted]
    assert buckets.count("A") == 3
    assert buckets.count("B") == 2
    assert buckets.count("C") == 2

    categories = [r.task_category for r in accepted]
    assert categories.count("native_app_synthesis") == 2
    assert categories.count("compiler_error_repair") == 1
    assert categories.count("furi_hal_api_usage") == 2
    assert categories.count("subghz_or_js_sdk") == 2


def test_accepted_candidates_provenance_and_ground_truth_stitching() -> None:
    pin = load_firmware_pin()
    mom_root = pin.momentum.resolve_path(PROJECT_ROOT)
    manifest_index = load_corpus_manifest_index(DEFAULT_MANIFEST_PATH)
    accepted = _load_jsonl_records(DEFAULT_DRY_RUN_OUT_DIR / "accepted.jsonl")

    seen_hashes: set[str] = set()
    for rec in accepted:
        assert rec.accepted is True
        assert rec.rejection_reasons == []
        assert rec.origin_type == "pinned_corpus"
        assert rec.source_repo == "Momentum-Firmware"
        assert rec.repo_key == "momentum"
        assert rec.git_commit == pin.momentum.git_commit
        assert rec.pin_version == pin.pin_version
        assert rec.license == "GPL-3.0"
        assert rec.verification.provenance_verified is True
        assert rec.verification.license_verified is True
        assert rec.verification.duplicate_detected is False
        assert rec.deduplication_hash not in seen_hashes
        seen_hashes.add(rec.deduplication_hash)

        # Verify every source_path against manifest.jsonl and Momentum-Firmware disk bytes
        assert len(rec.source_paths) >= 1
        for sp in rec.source_paths:
            assert sp in manifest_index, f"{sp} missing from manifest.jsonl"
            m_row = manifest_index[sp]
            disk_file = mom_root / sp
            assert disk_file.is_file(), f"{sp} missing on disk"
            disk_sha = hashlib.sha256(disk_file.read_bytes()).hexdigest()
            assert rec.git_blob_shas[sp] == m_row["git_blob_sha"]
            assert rec.sha256_hashes[sp] == m_row["sha256"]
            assert disk_sha == m_row["sha256"]

        # Verify ChatML structure and verbatim ground-truth code stitching
        assert len(rec.chatml_messages) == 3
        assert [m["role"] for m in rec.chatml_messages] == ["system", "user", "assistant"]
        assistant_content = rec.chatml_messages[2]["content"]
        assert detect_truncation_markers(assistant_content) == []
        for fname, exact_code in rec.exact_answer_files.items():
            assert f"### `{fname}`" in assistant_content
            assert exact_code.rstrip() in assistant_content
            assert detect_truncation_markers(exact_code) == []


def test_accepted_candidates_family_isolation_ufbt_and_resource_gates() -> None:
    oracle = SdkSymbolOracle()
    accepted = _load_jsonl_records(DEFAULT_DRY_RUN_OUT_DIR / "accepted.jsonl")

    for rec in accepted:
        assert rec.verification.family_leakage_clean is True
        assert rec.verification.truncation_clean is True
        assert rec.verification.api_compatibility_clean is True
        assert rec.verification.unavailable_api_calls == []
        assert rec.verification.resource_diagnostics_passed is True
        assert rec.verification.resource_finding_count == 0

        c_text = "\n".join(
            v for k, v in rec.exact_answer_files.items() if k.endswith((".c", ".h"))
        )
        audit = oracle.audit_c_code_api_calls(c_text) if c_text else {"exported_sdk_calls": [], "unavailable_api_calls": []}
        assert audit["unavailable_api_calls"] == []

        is_clean, reasons = check_candidate_against_held_out_families(
            rec.task_family,
            rec.source_paths,
            audit["exported_sdk_calls"],
        )
        assert is_clean is True, f"Contamination detected on {rec.candidate_id}: {reasons}"

        if rec.candidate_id == "acc_07_bucket_c_js_sdk_notify_delay":
            assert rec.verification.ufbt_build_ran is False
            assert "delay.js" in rec.exact_answer_files
            assert "notify.js" in rec.exact_answer_files
        else:
            assert rec.verification.ufbt_build_ran is True
            assert rec.verification.ufbt_build_succeeded is True
            assert rec.verification.compiler_error_count == 0
            assert len(rec.verification.fap_artifacts) == 1
            fap = rec.verification.fap_artifacts[0]
            assert fap["rel_path"].endswith(".fap")
            assert fap["size_bytes"] > 500
            assert len(fap["sha256"]) == 64

        if rec.task_category == "compiler_error_repair":
            assert rec.initial_broken_files
            assert rec.verification.initial_broken_state_verified is True
            assert rec.verification.initial_broken_error_count > 0


@pytest.mark.ufbt
def test_rejected_candidates_independent_gates_and_deduplication() -> None:
    rejected = {
        r.candidate_id: r
        for r in _load_jsonl_records(DEFAULT_DRY_RUN_OUT_DIR / "rejected.jsonl")
    }
    assert set(rejected.keys()) == {
        "rej_01_eval_family_leak",
        "rej_02_truncated_code",
        "rej_03_private_sdk_api",
        "rej_04_resource_leak_and_draw_delay",
        "rej_05_unverified_online_lead",
    }

    # 1. Held-out task family & path contamination
    r1 = rejected["rej_01_eval_family_leak"]
    assert r1.accepted is False
    assert r1.verification.family_leakage_clean is False
    assert any(reason.startswith("EVAL_FAMILY_CONTAMINATION") for reason in r1.rejection_reasons)
    assert any(reason.startswith("EVAL_PATH_CONTAMINATION") for reason in r1.rejection_reasons)

    # 2. Truncated code marker
    r2 = rejected["rej_02_truncated_code"]
    assert r2.accepted is False
    assert r2.verification.truncation_clean is False
    assert any(reason.startswith("CODE_TRUNCATION_MARKER_DETECTED") for reason in r2.rejection_reasons)

    # 3. Private SDK symbol (`storage_dir_rewind`)
    r3 = rejected["rej_03_private_sdk_api"]
    assert r3.accepted is False
    assert r3.verification.api_compatibility_clean is False
    assert "storage_dir_rewind" in r3.verification.unavailable_api_calls
    assert any(reason.startswith("PRIVATE_SDK_API_USED") for reason in r3.rejection_reasons)

    # 4. Static resource-lifecycle error (`FZ_RES_001` + `FZ_RES_003`) despite compiling with ufbt
    r4 = rejected["rej_04_resource_leak_and_draw_delay"]
    assert r4.accepted is False
    assert r4.verification.ufbt_build_ran is True
    assert r4.verification.ufbt_build_succeeded is True
    assert r4.verification.resource_diagnostics_passed is False
    assert r4.verification.resource_finding_count == 2
    assert any(reason.startswith("RESOURCE_LIFECYCLE_ERROR") for reason in r4.rejection_reasons)

    # 5. Unverified external discovery lead & unapproved license
    r5 = rejected["rej_05_unverified_online_lead"]
    assert r5.accepted is False
    assert r5.origin_type == "external_discovery_lead"
    assert r5.verification.provenance_verified is False
    assert r5.verification.license_verified is False
    assert any(
        reason.startswith("UNVERIFIED_EXTERNAL_DISCOVERY_LEAD") for reason in r5.rejection_reasons
    )
    assert any(reason.startswith("UNAPPROVED_LICENSE") for reason in r5.rejection_reasons)

    # 6. Deduplication gate check on duplicate seed
    manifest_index = load_corpus_manifest_index(DEFAULT_MANIFEST_PATH)
    oracle = SdkSymbolOracle()
    seeds = build_curated_dry_run_seeds(manifest_index)
    js_seed = next(s for s in seeds if s.candidate_id == "acc_07_bucket_c_js_sdk_notify_delay")
    seen_hashes: set[str] = set()
    first_rec = verify_and_build_candidate_record(js_seed, manifest_index, oracle, seen_hashes)
    assert first_rec.accepted is True
    dup_rec = verify_and_build_candidate_record(js_seed, manifest_index, oracle, seen_hashes)
    assert dup_rec.accepted is False
    assert dup_rec.verification.duplicate_detected is True
    assert any(reason.startswith("DUPLICATE_CANDIDATE_HASH") for reason in dup_rec.rejection_reasons)

    # 7. Boundary checks: missing application.fam on C candidate, single *_app symbol contamination, and license mismatch
    c_seed = next(s for s in seeds if s.candidate_id == "acc_01_bucket_a_thermo_app")
    no_fam_seed = c_seed.model_copy(
        update={
            "candidate_id": "rej_boundary_no_fam",
            "exact_answer_files": {
                name: content
                for name, content in c_seed.exact_answer_files.items()
                if name != "application.fam"
            },
        }
    )
    no_fam_rec = verify_and_build_candidate_record(no_fam_seed, manifest_index, oracle, set())
    assert no_fam_rec.accepted is False
    assert no_fam_rec.verification.ufbt_build_succeeded is False
    assert any(reason.startswith("FAM_MANIFEST_MISSING") for reason in no_fam_rec.rejection_reasons)

    lic_mismatch_seed = c_seed.model_copy(
        update={
            "candidate_id": "rej_boundary_lic_mismatch",
            "license": "MIT",  # Manifest records GPL-3.0 for this path
        }
    )
    lic_rec = verify_and_build_candidate_record(lic_mismatch_seed, manifest_index, oracle, set())
    assert lic_rec.accepted is False
    assert lic_rec.verification.license_verified is False
    assert any(reason.startswith("UNAPPROVED_LICENSE") for reason in lic_rec.rejection_reasons)

    is_clean_single_entry, entry_reasons = check_candidate_against_held_out_families(
        "train_family_custom",
        ["applications/examples/example_view_port/example_view_port.c"],
        ["example_view_dispatcher_app"],
    )
    assert is_clean_single_entry is False
    assert any(r.startswith("EVAL_SYMBOL_CONTAMINATION") for r in entry_reasons)
