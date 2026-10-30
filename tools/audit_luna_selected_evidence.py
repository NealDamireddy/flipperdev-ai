#!/usr/bin/env python3
"""Audit identity and receipt integrity for the Luna dataset's selected releases.

Read-only: the tool verifies selected releases and their review evidence, then
compares their accepted IDs (after selected quarantine) with the current export.
It writes only an optional JSON report; it never changes dataset or progress files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

import aggregate_luna_dataset as aggregate

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROGRESS = REPO_ROOT / "data" / "luna_dataset_1800" / "progress.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class AuditError(ValueError):
    """Raised when selected data fails an integrity or provenance check."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_hash(value: Any) -> str:
    return _sha256(aggregate._canonical_json(value))


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AuditError(f"Cannot read JSON {path}: {exc}") from exc


def normalize_session_identity(value: Any) -> str:
    """Return canonical UUID, accepting a known reviewer wrapper prefix."""
    if not isinstance(value, str) or not value.strip():
        raise AuditError("Missing session identity")
    identity = value.strip()
    prefix = "codex-luna-session:"
    if identity.lower().startswith(prefix):
        identity = identity[len(prefix) :].strip()
    try:
        return str(uuid.UUID(identity))
    except (ValueError, AttributeError) as exc:
        raise AuditError(f"Session identity is not a UUID: {value!r}") from exc


def _selected_release_records(progress: dict[str, Any]) -> list[dict[str, str]]:
    selected = progress.get("current_selected_releases")
    manifested = progress.get("selected_release_manifests")
    if not isinstance(selected, list) or not selected or any(not isinstance(item, str) for item in selected):
        raise AuditError("progress.json has no current_selected_releases list")
    expected: dict[str, str] = {}
    if not isinstance(manifested, list):
        raise AuditError("progress.json has no selected_release_manifests list")
    for item in manifested:
        if not isinstance(item, dict):
            raise AuditError("progress selected_release_manifests contains a malformed entry")
        path = item.get("path")
        digest = item.get("manifest_sha256")
        if not isinstance(path, str) or not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
            raise AuditError("progress selected_release_manifests contains an invalid path/hash")
        if path in expected:
            raise AuditError(f"progress repeats a selected release manifest: {path}")
        expected[path] = digest
    if len(set(selected)) != len(selected):
        raise AuditError("progress repeats a selected release path")
    if set(expected) != set(selected):
        raise AuditError("current_selected_releases and selected_release_manifests paths differ")
    result = []
    for release_path in selected:
        result.append({"path": release_path, "manifest_sha256": expected.get(release_path, "")})
    return result


def _resolve_workspace_path(workspace: Path, relative: Any, label: str, repo_root: Path) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative or "\x00" in relative:
        raise AuditError(f"{label} has an unsafe relative path")
    rel = PurePosixPath(relative)
    if rel.is_absolute() or any(part in {"", ".", ".."} for part in rel.parts):
        raise AuditError(f"{label} has an unsafe relative path: {relative!r}")
    try:
        resolved = workspace.joinpath(*rel.parts).resolve(strict=True)
        resolved.relative_to(workspace.resolve(strict=True))
        resolved.relative_to(repo_root.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise AuditError(f"{label} is missing or escapes its workspace: {relative}") from exc
    if not resolved.is_file():
        raise AuditError(f"{label} is not a regular file: {relative}")
    return resolved


def _read_receipts_file(path: Path) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        return {}
    receipts: dict[str, dict[str, Any]] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise AuditError(f"Cannot read review receipts {path}: {exc}") from exc
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AuditError(f"Malformed review receipt at {path}:{line_number}: {exc}") from exc
        candidate_id = record.get("candidate_id") if isinstance(record, dict) else None
        if not isinstance(candidate_id, str) or not candidate_id:
            raise AuditError(f"Review receipt has no candidate ID at {path}:{line_number}")
        if candidate_id in receipts:
            raise AuditError(f"Duplicate review receipt for {candidate_id} in {path}")
        receipts[candidate_id] = record
    return receipts


def _find_reviews_file(candidate_workspace: Path, dataset_root: Path, candidate_id: str) -> Path | None:
    current = candidate_workspace
    while True:
        candidate = current / "reviews.jsonl"
        if candidate.is_file():
            receipts = _read_receipts_file(candidate)
            if candidate_id in receipts:
                return candidate
        if current == dataset_root or dataset_root not in current.parents:
            break
        current = current.parent
    return None


def _audit_receipt(
    candidate_id: str,
    row: dict[str, Any],
    manifest: dict[str, Any],
    checkpoint: dict[str, Any],
    candidate_workspace: Path,
    dataset_root: Path,
    repo_root: Path,
) -> dict[str, Any]:
    row_hash = row.get("review_sha256")
    if not isinstance(row_hash, str) or not SHA256_RE.fullmatch(row_hash):
        raise AuditError(f"{candidate_id}: accepted row has no valid review_sha256")
    checkpoint_reviews = checkpoint.get("reviews")
    receipt = checkpoint_reviews.get(candidate_id) if isinstance(checkpoint_reviews, dict) else None
    if not isinstance(receipt, dict):
        raise AuditError(f"{candidate_id}: checkpoint has no review receipt")
    checkpoint_hash = _canonical_hash(receipt)
    review_hashes = manifest.get("review_hashes")
    if not isinstance(review_hashes, dict):
        raise AuditError(f"{candidate_id}: release manifest has no review_hashes map")
    manifest_hash = review_hashes.get(candidate_id)
    if checkpoint_hash != row_hash or manifest_hash != row_hash:
        raise AuditError(
            f"{candidate_id}: checkpoint/manifest review receipt hash does not match accepted row"
        )
    if receipt.get("candidate_id") != candidate_id or receipt.get("verdict") != "accepted":
        raise AuditError(f"{candidate_id}: checkpoint receipt is not an accepted receipt for this row")
    if receipt.get("answer_sha256") != row.get("answer_sha256"):
        raise AuditError(f"{candidate_id}: review receipt answer hash does not match accepted answer")

    generator = aggregate._native_luna_generator(manifest, candidate_id)
    generator_identity = normalize_session_identity(generator.get("session_id"))
    reviewer_identity = normalize_session_identity(receipt.get("reviewer"))
    if reviewer_identity == generator_identity:
        raise AuditError(f"{candidate_id}: reviewer and generator session identities are the same")

    evidence_path = _resolve_workspace_path(
        candidate_workspace, receipt.get("evidence_path"), f"{candidate_id} review evidence", repo_root
    )
    evidence_hash = receipt.get("evidence_sha256")
    if not isinstance(evidence_hash, str) or not SHA256_RE.fullmatch(evidence_hash):
        raise AuditError(f"{candidate_id}: review receipt has no valid evidence hash")
    if _sha256(evidence_path.read_bytes()) != evidence_hash:
        raise AuditError(f"{candidate_id}: review evidence file hash changed")

    reviews_file = _find_reviews_file(candidate_workspace, dataset_root, candidate_id)
    if reviews_file is None:
        raise AuditError(f"{candidate_id}: no workspace reviews.jsonl contains its receipt")
    disk_receipt = _read_receipts_file(reviews_file).get(candidate_id)
    if disk_receipt != receipt:
        raise AuditError(f"{candidate_id}: checkpoint receipt differs from reviews.jsonl")
    return generator


def _verify_export(export_dir: Path, progress: dict[str, Any], repo_root: Path) -> tuple[dict[str, set[str]], dict[str, Any], dict[str, dict[str, Any]]]:
    try:
        export_dir = export_dir.expanduser().resolve(strict=True)
        export_dir.relative_to(repo_root.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise AuditError("Selected export is missing or outside the workspace") from exc
    manifest_path = export_dir / "manifest.json"
    manifest = _read_json(manifest_path)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files_sha256"), dict):
        raise AuditError("Selected export has an invalid manifest")
    required = {f"{split}.jsonl" for split in aggregate.SPLITS}
    if not required.issubset(manifest["files_sha256"]):
        raise AuditError("Selected export manifest omits a split file hash")
    actual_manifest_hash = _sha256(manifest_path.read_bytes())
    if progress.get("export_manifest_sha256") != actual_manifest_hash:
        raise AuditError("progress export_manifest_sha256 does not match selected export manifest")
    for rel_name, expected_hash in sorted(manifest["files_sha256"].items()):
        rel = aggregate._safe_manifest_path(rel_name)
        try:
            path = export_dir.joinpath(*rel.parts).resolve(strict=True)
            path.relative_to(export_dir)
        except (OSError, ValueError) as exc:
            raise AuditError(f"Selected export file missing or escapes output: {rel_name}") from exc
        if _sha256(path.read_bytes()) != expected_hash:
            raise AuditError(f"Selected export file hash mismatch: {rel_name}")

    split_ids: dict[str, set[str]] = {split: set() for split in aggregate.SPLITS}
    exported_rows: dict[str, dict[str, Any]] = {}
    for split in aggregate.SPLITS:
        for row in aggregate._read_jsonl(export_dir / f"{split}.jsonl"):
            if not isinstance(row, dict) or row.get("accepted") is not True or row.get("split") != split:
                raise AuditError(f"Selected export contains an invalid accepted row in {split}")
            candidate_id = row.get("candidate_id")
            if not isinstance(candidate_id, str) or not candidate_id:
                raise AuditError(f"Selected export contains a row without candidate_id in {split}")
            if any(candidate_id in ids for ids in split_ids.values()):
                raise AuditError(f"Selected export repeats candidate ID {candidate_id}")
            split_ids[split].add(candidate_id)
            exported_rows[candidate_id] = row
    return split_ids, manifest, exported_rows


def audit_selected(progress_path: Path, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    repo_root = repo_root.expanduser().resolve(strict=True)
    try:
        progress_path = progress_path.expanduser().resolve(strict=True)
        progress_path.relative_to(repo_root)
    except (OSError, ValueError) as exc:
        raise AuditError("progress.json is missing or outside workspace") from exc
    progress = _read_json(progress_path)
    if not isinstance(progress, dict):
        raise AuditError("progress.json is not an object")
    dataset_root = progress_path.parent
    releases = _selected_release_records(progress)
    selected_ids: dict[str, set[str]] = {split: set() for split in aggregate.SPLITS}
    selected_rows_by_id: dict[str, dict[str, Any]] = {}
    rejected_count = 0
    review_count = 0
    evidence_count = 0
    generators_by_id: dict[str, dict[str, Any]] = {}
    verified_release_count = 0
    verified_release_file_count = 0
    selected_paths: set[Path] = set()
    for item in releases:
        relative_release = PurePosixPath(item["path"])
        if relative_release.is_absolute() or any(part in {"", ".", ".."} for part in relative_release.parts):
            raise AuditError(f"Unsafe selected release path: {item['path']!r}")
        release_arg = dataset_root.joinpath(*relative_release.parts)
        release_dir, manifest, manifest_hash, file_hashes = aggregate._load_and_verify_release(release_arg)
        try:
            release_dir.relative_to(repo_root)
        except ValueError as exc:
            raise AuditError(f"Selected release escapes workspace: {item['path']}") from exc
        if release_dir in selected_paths:
            raise AuditError(f"Selected release repeated: {item['path']}")
        selected_paths.add(release_dir)
        if item["manifest_sha256"] and item["manifest_sha256"] != manifest_hash:
            raise AuditError(f"progress manifest hash mismatch for {item['path']}")
        checkpoint_path = release_dir.parent / "checkpoint.json"
        checkpoint = _read_json(checkpoint_path)
        if not isinstance(checkpoint, dict):
            raise AuditError(f"Invalid checkpoint for selected release {item['path']}")
        candidate_workspace = release_dir.parents[1]
        release_counts = {split: 0 for split in aggregate.SPLITS}
        for split in aggregate.SPLITS:
            for row in aggregate._read_jsonl(release_dir / f"{split}.jsonl"):
                if not isinstance(row, dict) or row.get("accepted") is not True:
                    raise AuditError(f"Selected release has a non-accepted row in {split}.jsonl")
                candidate_id = row.get("candidate_id")
                if not isinstance(candidate_id, str) or not candidate_id:
                    raise AuditError(f"Selected release has a row without candidate_id")
                if row.get("split") != split:
                    raise AuditError(f"{candidate_id}: release split declaration mismatch")
                if candidate_id not in manifest.get("candidate_ids", []):
                    raise AuditError(f"{candidate_id}: accepted row is absent from release candidate_ids")
                if candidate_id in selected_ids[split] or any(candidate_id in s for s in selected_ids.values()):
                    raise AuditError(f"Candidate {candidate_id} appears twice in selected releases")
                generators_by_id[candidate_id] = _audit_receipt(
                    candidate_id, row, manifest, checkpoint, candidate_workspace, dataset_root, repo_root
                )
                selected_ids[split].add(candidate_id)
                selected_rows_by_id[candidate_id] = row
                release_counts[split] += 1
                review_count += 1
                evidence_count += 1
        rejected_path = release_dir / "rejected.jsonl"
        if rejected_path.is_file():
            rejected_count += len(aggregate._read_jsonl(rejected_path))
        verified_release_count += 1
        verified_release_file_count += len(file_hashes)

    quarantine_path = progress.get("quarantine")
    if quarantine_path:
        qpath = Path(quarantine_path)
        if not qpath.is_absolute():
            qpath = dataset_root / qpath
        try:
            qpath = qpath.resolve(strict=True)
            qpath.relative_to(repo_root)
        except (OSError, ValueError) as exc:
            raise AuditError("Selected quarantine file is missing or outside workspace") from exc
        quarantine_entries, quarantine_hash = aggregate._load_quarantine(qpath)
        if progress.get("quarantine_sha256") != quarantine_hash:
            raise AuditError("progress quarantine_sha256 does not match selected quarantine file")
    else:
        quarantine_entries, quarantine_hash = {}, None
    all_selected_ids = set().union(*selected_ids.values())
    unknown_quarantine = set(quarantine_entries) - all_selected_ids
    if unknown_quarantine:
        raise AuditError(f"Quarantine names IDs absent from selected accepted releases: {sorted(unknown_quarantine)[:5]}")
    expected_export_ids = all_selected_ids - set(quarantine_entries)
    expected_export_ids_by_split = {
        split: selected_ids[split] - set(quarantine_entries)
        for split in aggregate.SPLITS
    }

    export_value = progress.get("export")
    if not isinstance(export_value, str) or not export_value:
        raise AuditError("progress.json has no selected export path")
    export_dir = Path(export_value)
    if not export_dir.is_absolute():
        export_dir = dataset_root / export_dir
    export_ids_by_split, export_manifest, exported_rows = _verify_export(export_dir, progress, repo_root)
    export_ids = set().union(*export_ids_by_split.values())
    if export_ids_by_split != expected_export_ids_by_split:
        split_differences = {}
        for split in aggregate.SPLITS:
            missing = sorted(expected_export_ids_by_split[split] - export_ids_by_split[split])
            extra = sorted(export_ids_by_split[split] - expected_export_ids_by_split[split])
            if missing or extra:
                split_differences[split] = {"missing": missing[:5], "extra": extra[:5]}
        raise AuditError(f"Selected export IDs are assigned to the wrong split or missing: {split_differences}")
    for candidate_id, exported_row in exported_rows.items():
        source_row = selected_rows_by_id.get(candidate_id)
        provenance = generators_by_id.get(candidate_id)
        if source_row is None or provenance is None:
            raise AuditError(f"{candidate_id}: exported row has no selected release source")
        expected_row = dict(source_row)
        expected_row["generator"] = provenance
        if exported_row != expected_row:
            raise AuditError(f"{candidate_id}: exported row payload differs from selected release record")
    if export_ids != expected_export_ids:
        missing = sorted(expected_export_ids - export_ids)
        extra = sorted(export_ids - expected_export_ids)
        raise AuditError(f"Selected export accepted IDs mismatch; missing={missing[:5]}, extra={extra[:5]}")
    quarantined_ids = all_selected_ids - expected_export_ids
    exported_counts = {split: len(ids) for split, ids in export_ids_by_split.items()}
    if progress.get("accepted") != len(export_ids):
        raise AuditError("progress accepted count does not match selected export rows")
    if progress.get("accepted_splits") != exported_counts:
        raise AuditError("progress accepted_splits does not match selected export rows")
    if export_manifest.get("accepted_candidate_count") != len(export_ids):
        raise AuditError("export manifest accepted count does not match selected export rows")
    if export_manifest.get("accepted_counts") != exported_counts:
        raise AuditError("export manifest split counts do not match selected export rows")
    if export_manifest.get("quarantined_candidate_count") != len(quarantined_ids):
        raise AuditError("export manifest quarantined count does not match selected quarantine")
    if export_manifest.get("quarantine_sha256") != quarantine_hash:
        raise AuditError("export manifest quarantine hash does not match selected quarantine")

    return {
        "status": "passed",
        "progress_path": str(progress_path.relative_to(repo_root)),
        "selected_export": str(export_dir.relative_to(repo_root)),
        "selected_release_count": verified_release_count,
        "verified_release_file_count": verified_release_file_count,
        "accepted_review_receipts_verified": review_count,
        "review_evidence_files_verified": evidence_count,
        "selected_accepted_before_quarantine": len(all_selected_ids),
        "selected_quarantined_accepted_rows": len(quarantined_ids),
        "selected_historical_rejected_rows": rejected_count,
        "exported_accepted_rows": len(export_ids),
        "exported_split_counts": exported_counts,
        "quarantine_sha256": quarantine_hash,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS)
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--output", type=Path, help="optional JSON report path; default stdout")
    args = parser.parse_args(argv)
    try:
        report = audit_selected(args.progress, args.repo_root)
        code = 0
    except (AuditError, aggregate.AggregateError, OSError, KeyError, TypeError, ValueError) as exc:
        report = {"status": "failed", "errors": [str(exc)]}
        code = 1
    serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        output = args.output.expanduser()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(serialized, encoding="utf-8")
    else:
        sys.stdout.write(serialized)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
