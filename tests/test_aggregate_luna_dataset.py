from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tools.aggregate_luna_dataset import AggregateError, aggregate_releases


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def write_release(
    root: Path,
    rows_by_split: dict[str, list[dict]],
    *,
    model: str = "gpt-6-luna",
    license_files: dict[str, bytes] | None = None,
) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    attribution: dict[str, dict] = {}
    generator_versions: dict[str, dict] = {}
    candidate_ids: list[str] = []
    for split, rows in rows_by_split.items():
        for row in rows:
            candidate_ids.append(row["candidate_id"])
            generator_versions[row["candidate_id"]] = {
                "original": {
                    "model": model,
                    "effort": "medium",
                    "method": "native_agent_authored",
                    "session_id": "test-session",
                },
                "pipeline_stage": "replay",
            }
            for source_path in row["source_paths"]:
                attribution[source_path] = {
                    "sha256": row["sha256_hashes"][source_path],
                    "git_blob_sha": row["git_blob_shas"][source_path],
                    "git_commit": row["git_commit"],
                    "source_repo": row["source_repo"],
                    "license": row["license"],
                    "license_basis": "repository_LICENSE",
                }

    files: dict[str, bytes] = {}
    for split in ("train", "validation", "test"):
        files[f"{split}.jsonl"] = b"".join(canonical(row) + b"\n" for row in rows_by_split.get(split, []))
    files["rejected.jsonl"] = b""
    files["sources_licenses.json"] = canonical(attribution) + b"\n"
    files.update(license_files or {})
    for rel, content in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    manifest = {
        "schema_version": 1,
        "candidate_ids": sorted(candidate_ids),
        "generator_versions": generator_versions,
        "files_sha256": {
            rel: hashlib.sha256(content).hexdigest() for rel, content in sorted(files.items())
        },
    }
    (root / "manifest.json").write_bytes(canonical(manifest) + b"\n")
    return root


def make_row(candidate_id: str, split: str, family: str, source: str) -> dict:
    answer_files = {"application.fam": f"appid={candidate_id}\n", "main.c": "int main(void) { return 0; }\n"}
    source_sha = hashlib.sha256(source.encode()).hexdigest()
    blob_sha = hashlib.sha1(source.encode()).hexdigest()
    return {
        "accepted": True,
        "candidate_id": candidate_id,
        "split": split,
        "task_family": family,
        "exact_answer_files": answer_files,
        "answer_sha256": hashlib.sha256(canonical(answer_files)).hexdigest(),
        "source_paths": [source],
        "sha256_hashes": {source: source_sha},
        "git_blob_shas": {source: blob_sha},
        "git_commit": "d3f89dfe2ef6b01839201598e9be1590cba80322",
        "source_repo": "Momentum-Firmware",
        "license": "GPL-3.0",
        "task_category": "furi_hal_api_usage",
        "initial_broken_files": {},
        "review_sha256": "c" * 64,
        "verification": {
            "provenance_verified": True,
            "license_verified": True,
            "family_leakage_clean": True,
            "truncation_clean": True,
            "api_compatibility_clean": True,
            "ufbt_build_ran": True,
            "ufbt_build_succeeded": True,
            "resource_diagnostics_passed": True,
            "initial_broken_state_verified": True,
            "duplicate_detected": False,
            "compiler_error_count": 0,
            "resource_finding_count": 0,
            "initial_broken_error_count": 0,
            "unavailable_api_calls": [],
        },
        "rejection_reasons": [],
    }


def write_registry(path: Path, families: dict[str, str]) -> Path:
    path.write_bytes(canonical({"families": [{"family": k, "split": v} for k, v in families.items()]}))
    return path


def test_tampered_release_file_is_rejected(tmp_path: Path) -> None:
    release = write_release(
        tmp_path / "release",
        {"train": [make_row("c1", "train", "family_train", "src/a.h")]},
    )
    with (release / "train.jsonl").open("ab") as stream:
        stream.write(b"{}\n")
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})

    with pytest.raises(AggregateError, match="hash mismatch"):
        aggregate_releases([release], tmp_path / "export", registry)
    assert not (tmp_path / "export").exists()


def test_duplicate_candidate_across_selected_releases_fails_closed(tmp_path: Path) -> None:
    first = write_release(
        tmp_path / "release-a",
        {"train": [make_row("same", "train", "family_train", "src/a.h")]},
    )
    second = write_release(
        tmp_path / "release-b",
        {"train": [make_row("same", "train", "family_train", "src/b.h")]},
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})

    with pytest.raises(AggregateError, match="appears in more than one"):
        aggregate_releases([first, second], tmp_path / "export", registry)


def test_task_family_cannot_cross_splits(tmp_path: Path) -> None:
    train_release = write_release(
        tmp_path / "release-train",
        {"train": [make_row("train-1", "train", "family_shared", "src/a.h")]},
    )
    validation_release = write_release(
        tmp_path / "release-validation",
        {"validation": [make_row("val-1", "validation", "family_shared", "src/b.h")]},
    )
    registry = write_registry(tmp_path / "families.json", {"family_shared": "train"})

    with pytest.raises(AggregateError, match="crosses splits"):
        aggregate_releases(
            [train_release, validation_release], tmp_path / "export", registry
        )


def test_qwen_generator_provenance_is_rejected(tmp_path: Path) -> None:
    release = write_release(
        tmp_path / "release",
        {"train": [make_row("c1", "train", "family_train", "src/a.h")]},
        model="qwen2.5-coder",
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})

    with pytest.raises(AggregateError, match="native Luna provenance"):
        aggregate_releases([release], tmp_path / "export", registry)


def test_compiler_repair_with_positive_initial_error_is_accepted(tmp_path: Path) -> None:
    row = make_row("repair-1", "train", "family_train", "src/a.h")
    row["task_category"] = "compiler_error_repair"
    row["initial_broken_files"] = {
        "application.fam": "App(appid='repair-1')\n",
        "main.c": "int32_t main(void) { return missing_sdk_call(); }\n",
    }
    row["verification"]["initial_broken_error_count"] = 1
    release = write_release(tmp_path / "release", {"train": [row]})
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})

    result = aggregate_releases([release], tmp_path / "export", registry)
    exported = json.loads((tmp_path / "export" / "train.jsonl").read_text())
    assert result["accepted_candidate_count"] == 1
    assert exported["initial_broken_files"] == row["initial_broken_files"]
    assert exported["verification"]["initial_broken_error_count"] == 1


def test_compiler_repair_with_zero_initial_errors_is_rejected(tmp_path: Path) -> None:
    row = make_row("repair-0", "train", "family_train", "src/a.h")
    row["task_category"] = "compiler_error_repair"
    row["initial_broken_files"] = {
        "application.fam": "App(appid='repair-0')\n",
        "main.c": "int32_t main(void) { return 0; }\n",
    }
    row["verification"]["initial_broken_error_count"] = 0
    release = write_release(tmp_path / "release", {"train": [row]})
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})

    with pytest.raises(AggregateError, match="verified initial compiler error"):
        aggregate_releases([release], tmp_path / "export", registry)


def test_success_is_deterministic_and_preserves_attribution(tmp_path: Path) -> None:
    train = write_release(
        tmp_path / "release-train",
        {
            "train": [
                make_row("train-b", "train", "family_train", "src/train.h"),
                make_row("train-a", "train", "family_train", "src/train.h"),
            ]
        },
    )
    validation = write_release(
        tmp_path / "release-validation",
        {"validation": [make_row("val-a", "validation", "family_validation", "src/val.h")]},
    )
    registry = write_registry(
        tmp_path / "families.json",
        {"family_train": "train", "family_validation": "validation"},
    )
    output = tmp_path / "export"

    first = aggregate_releases([validation, train], output, registry)
    first_bytes = {p.relative_to(output).as_posix(): p.read_bytes() for p in output.rglob("*") if p.is_file()}
    second = aggregate_releases([train, validation], output, registry)
    second_bytes = {p.relative_to(output).as_posix(): p.read_bytes() for p in output.rglob("*") if p.is_file()}

    assert first_bytes == second_bytes
    assert first["accepted_counts"] == {"train": 2, "validation": 1, "test": 0}
    assert first["accepted_candidate_count"] == 3
    assert first["unique_answer_count"] == 3
    assert second["reused_identical_export"] is True
    assert not (output / "rejected.jsonl").exists()
    train_rows = [json.loads(line) for line in (output / "train.jsonl").read_text().splitlines()]
    assert [row["candidate_id"] for row in train_rows] == ["train-a", "train-b"]
    assert all(row["generator"]["model"] == "gpt-6-luna" for row in train_rows)
    exported_attribution = json.loads((output / "sources_licenses.json").read_text())
    assert exported_attribution["src/train.h"]["license"] == "GPL-3.0"
    output_manifest = json.loads((output / "manifest.json").read_text())
    assert len(output_manifest["inputs"]) == 2
    assert output_manifest["source_license_attribution"] == exported_attribution


def test_different_existing_export_is_never_overwritten(tmp_path: Path) -> None:
    release = write_release(
        tmp_path / "release",
        {"train": [make_row("c1", "train", "family_train", "src/a.h")]},
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})
    output = tmp_path / "export"
    aggregate_releases([release], output, registry)
    (output / "train.jsonl").write_bytes(b"different existing artifact\n")

    with pytest.raises(AggregateError, match="Refusing to overwrite"):
        aggregate_releases([release], output, registry)
    assert (output / "train.jsonl").read_bytes() == b"different existing artifact\n"


def test_retained_license_text_is_copied_and_hash_conflicts_fail(tmp_path: Path) -> None:
    license_text = b"GPL-3.0 license text\n"
    row = make_row("c1", "train", "family_train", "src/a.h")
    release = write_release(
        tmp_path / "release", {"train": [row]},
        license_files={"licenses/Momentum-Firmware-LICENSE": license_text},
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})
    output = tmp_path / "export"
    aggregate_releases([release], output, registry)
    copied = output / "licenses/Momentum-Firmware-LICENSE"
    assert copied.read_bytes() == license_text
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["files_sha256"]["licenses/Momentum-Firmware-LICENSE"] == hashlib.sha256(license_text).hexdigest()
    assert manifest["files_sha256"]["train.jsonl"] == hashlib.sha256((output / "train.jsonl").read_bytes()).hexdigest()
    assert len(manifest["family_registry_sha256"]) == 64

    other = write_release(
        tmp_path / "release-other",
        {"validation": [make_row("v1", "validation", "family_validation", "src/b.h")]},
        license_files={"licenses/Momentum-Firmware-LICENSE": b"different text\n"},
    )
    cross_registry = write_registry(
        tmp_path / "cross-families.json",
        {"family_train": "train", "family_validation": "validation"},
    )
    with pytest.raises(AggregateError, match="Conflicting retained license file content"):
        aggregate_releases([release, other], tmp_path / "conflict-export", cross_registry)


def test_saved_registry_snapshot_rebuild_is_stable_after_registry_expansion(tmp_path: Path) -> None:
    release = write_release(
        tmp_path / "release",
        {"train": [make_row("c1", "train", "family_train", "src/a.h")]},
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})
    output = tmp_path / "export"

    aggregate_releases([release], output, registry)
    original_tree = {
        path.relative_to(output).as_posix(): path.read_bytes()
        for path in output.rglob("*") if path.is_file()
    }
    saved_registry = output / "family_registry.json"
    assert saved_registry.read_bytes() == registry.read_bytes()
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["family_registry_file"] == "family_registry.json"
    assert manifest["files_sha256"]["family_registry.json"] == hashlib.sha256(
        saved_registry.read_bytes()
    ).hexdigest()

    write_registry(
        registry,
        {"family_train": "train", "new_family_added_later": "validation"},
    )
    with pytest.raises(AggregateError, match="Refusing to overwrite"):
        aggregate_releases([release], output, registry)

    rebuilt = aggregate_releases([release], output, saved_registry)
    rebuilt_tree = {
        path.relative_to(output).as_posix(): path.read_bytes()
        for path in output.rglob("*") if path.is_file()
    }
    assert rebuilt["reused_identical_export"] is True
    assert rebuilt_tree == original_tree



def write_quarantine(path: Path, evidence: Path, candidate_ids: list[str]) -> Path:
    evidence.write_text("reviewed diversity evidence\n")
    digest = hashlib.sha256(evidence.read_bytes()).hexdigest()
    doc = {
        "schema_version": 1, "reviewer": "reviewer-session",
        "evidence_path": evidence.name, "evidence_sha256": digest,
        "entries": [{"candidate_id": cid, "reason": "independent review reason"} for cid in candidate_ids],
    }
    path.write_bytes(canonical(doc) + b"\n")
    return path


def test_quarantine_excludes_only_named_rows_and_preserves_evidence(tmp_path: Path) -> None:
    release = write_release(
        tmp_path / "release",
        {"train": [make_row("keep", "train", "family_train", "src/a.h"),
                   make_row("drop", "train", "family_train", "src/b.h")]},
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})
    quarantine = write_quarantine(tmp_path / "quarantine.json", tmp_path / "evidence.txt", ["drop"])
    output = tmp_path / "export"
    result = aggregate_releases([release], output, registry, quarantine)
    rows = [json.loads(line) for line in (output / "train.jsonl").read_text().splitlines()]
    excluded = json.loads((output / "quarantined.jsonl").read_text())
    assert [row["candidate_id"] for row in rows] == ["keep"]
    assert excluded["candidate_id"] == "drop" and excluded["row"]["candidate_id"] == "drop"
    assert result["quarantined_candidate_count"] == 1
    assert result["accepted_candidate_count"] == 1
    assert result["quarantine_sha256"] == hashlib.sha256(quarantine.read_bytes()).hexdigest()


def test_quarantine_unknown_id_and_tampered_evidence_fail_closed(tmp_path: Path) -> None:
    release = write_release(
        tmp_path / "release",
        {"train": [make_row("present", "train", "family_train", "src/a.h")]},
    )
    registry = write_registry(tmp_path / "families.json", {"family_train": "train"})
    qfile = write_quarantine(tmp_path / "quarantine.json", tmp_path / "evidence.txt", ["absent"])
    with pytest.raises(AggregateError, match="unknown candidate IDs"):
        aggregate_releases([release], tmp_path / "unknown", registry, qfile)
    (tmp_path / "evidence.txt").write_text("tampered\n")
    with pytest.raises(AggregateError, match="evidence hash mismatch"):
        aggregate_releases([release], tmp_path / "tampered", registry, qfile)


def test_sol_repair_requires_bound_luna_parent():
    from tools.aggregate_luna_dataset import validate_native_generator
    parent = {"model": "gpt-6-luna", "effort": "medium", "method": "native_agent_authored", "session_id": "original-author"}
    repair = {"model": "gpt-6.1-sol", "effort": "medium", "method": "native_agent_authored", "session_id": "repair-author",
              "revision_of": {"candidate_id": "row1", "answer_sha256": "a" * 64, "generator": parent}}
    validate_native_generator(repair, "row1")
    for broken in [{**repair, "revision_of": {}}, {**repair, "revision_of": {**repair["revision_of"], "answer_sha256": "bad"}},
                   {**repair, "session_id": "original-author"}, {**repair, "model": "arbitrary-model"}]:
        with pytest.raises(AggregateError):
            validate_native_generator(broken, "row1")
    with pytest.raises(AggregateError):
        validate_native_generator(repair, "different-row")
