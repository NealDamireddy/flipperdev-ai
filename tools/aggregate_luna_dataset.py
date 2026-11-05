#!/usr/bin/env python3
"""Aggregate explicitly selected, completed Luna dataset releases.

This exporter accepts only release directories produced by the dataset
pipeline. It verifies each release manifest and accepted record before
publishing a deterministic train/validation/test export.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any, Sequence


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO_ROOT / "data" / "luna_dataset_1800" / "export"
DEFAULT_FAMILY_REGISTRY = REPO_ROOT / "data" / "luna_dataset_1800" / "family_registry.json"
SPLITS = ("train", "validation", "test")
REQUIRED_TRUE_FLAGS = (
    "provenance_verified",
    "license_verified",
    "family_leakage_clean",
    "truncation_clean",
    "api_compatibility_clean",
    "ufbt_build_ran",
    "ufbt_build_succeeded",
    "resource_diagnostics_passed",
    "initial_broken_state_verified",
)
REQUIRED_ZERO_COUNTS = (
    "compiler_error_count",
    "resource_finding_count",
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class AggregateError(ValueError):
    """Raised when an input release or destination is unsafe to aggregate."""


def _canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AggregateError(f"Cannot read JSON {path}: {exc}") from exc


def _safe_manifest_path(value: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        raise AggregateError(f"Unsafe release manifest path: {value!r}")
    rel = PurePosixPath(value)
    if rel.is_absolute() or any(part in {"", ".", ".."} for part in rel.parts):
        raise AggregateError(f"Unsafe release manifest path: {value!r}")
    return rel


def _load_and_verify_release(release_arg: Path) -> tuple[Path, dict[str, Any], str, dict[str, str]]:
    path = release_arg.expanduser().resolve()
    if path.is_file() and path.name == "manifest.json":
        release_dir = path.parent
        manifest_path = path
    else:
        release_dir = path
        manifest_path = release_dir / "manifest.json"
    if not manifest_path.is_file():
        raise AggregateError(f"Release has no manifest.json: {release_arg}")

    manifest = _read_json(manifest_path)
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise AggregateError(f"Unsupported release manifest: {manifest_path}")
    files = manifest.get("files_sha256")
    if not isinstance(files, dict) or not files:
        raise AggregateError(f"Release manifest has no files_sha256 map: {manifest_path}")

    verified_files: dict[str, str] = {}
    for rel_name, expected_hash in sorted(files.items()):
        rel = _safe_manifest_path(rel_name)
        if not isinstance(expected_hash, str) or not SHA256_RE.fullmatch(expected_hash):
            raise AggregateError(f"Invalid SHA-256 in release manifest for {rel_name!r}")
        file_path = release_dir.joinpath(*rel.parts)
        try:
            resolved = file_path.resolve(strict=True)
            resolved.relative_to(release_dir.resolve())
        except (OSError, ValueError) as exc:
            raise AggregateError(f"Release file is missing or escapes release: {rel_name}") from exc
        if not resolved.is_file():
            raise AggregateError(f"Release entry is not a file: {rel_name}")
        actual_hash = _sha256(resolved.read_bytes())
        if actual_hash != expected_hash:
            raise AggregateError(f"Release file hash mismatch: {rel_name}")
        verified_files[rel.as_posix()] = expected_hash

    required = {f"{split}.jsonl" for split in SPLITS} | {"sources_licenses.json"}
    missing = required - verified_files.keys()
    if missing:
        raise AggregateError(
            f"Completed release is missing required hashed files: {', '.join(sorted(missing))}"
        )
    candidate_ids = manifest.get("candidate_ids")
    if not isinstance(candidate_ids, list) or any(not isinstance(cid, str) for cid in candidate_ids):
        raise AggregateError(f"Release manifest has an invalid candidate_ids list: {manifest_path}")
    if len(set(candidate_ids)) != len(candidate_ids):
        raise AggregateError(f"Release manifest repeats candidate IDs: {manifest_path}")
    generator_versions = manifest.get("generator_versions")
    if not isinstance(generator_versions, dict):
        raise AggregateError(f"Release manifest has no generator_versions map: {manifest_path}")

    return release_dir, manifest, _sha256(manifest_path.read_bytes()), verified_files


def validate_native_generator(generator: Any, candidate_id: str) -> None:
    """Accept original Luna authorship or explicitly bound Sol repair authorship."""
    common = isinstance(generator, dict) and (
        generator.get("effort") == "medium"
        and generator.get("method") == "native_agent_authored"
        and isinstance(generator.get("session_id"), str)
        and bool(generator["session_id"].strip())
    )
    if common and generator.get("model") == "gpt-6-luna":
        return
    parent = generator.get("revision_of") if common else None
    if common and generator.get("model") == "gpt-6.1-sol" and isinstance(parent, dict):
        original = parent.get("generator")
        if (parent.get("candidate_id") == candidate_id
            and isinstance(parent.get("answer_sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", parent["answer_sha256"])
            and isinstance(original, dict)
            and original.get("model") == "gpt-6-luna"
            and original.get("effort") == "medium"
            and original.get("method") == "native_agent_authored"
            and isinstance(original.get("session_id"), str)
            and bool(original["session_id"].strip())
            and original["session_id"] != generator["session_id"]):
            return
    raise AggregateError(f"Candidate {candidate_id} lacks known native Luna provenance or bound Sol repair provenance")


def _native_luna_generator(manifest: dict[str, Any], candidate_id: str) -> dict[str, Any]:
    versions = manifest["generator_versions"]
    entry = versions.get(candidate_id)
    if not isinstance(entry, dict):
        raise AggregateError(f"No generator provenance for accepted candidate {candidate_id}")
    generator = entry.get("original", entry)
    if not isinstance(generator, dict):
        raise AggregateError(f"Malformed generator provenance for {candidate_id}")
    validate_native_generator(generator, candidate_id)
    return dict(generator)


def _verify_candidate(row: Any, split: str, manifest: dict[str, Any],
                      attribution: dict[str, Any]) -> tuple[dict[str, Any], str, dict[str, Any]]:
    if not isinstance(row, dict):
        raise AggregateError(f"Non-object record in {split}.jsonl")
    candidate_id = row.get("candidate_id")
    if not isinstance(candidate_id, str) or not candidate_id:
        raise AggregateError(f"Record in {split}.jsonl has no candidate_id")
    if row.get("accepted") is not True:
        raise AggregateError(f"Candidate {candidate_id} is not accepted")
    if row.get("split") != split:
        raise AggregateError(
            f"Candidate {candidate_id} is in {split}.jsonl but declares split {row.get('split')!r}"
        )
    if candidate_id not in manifest["candidate_ids"]:
        raise AggregateError(f"Candidate {candidate_id} is absent from release candidate_ids")

    verification = row.get("verification")
    if not isinstance(verification, dict):
        raise AggregateError(f"Candidate {candidate_id} has no verification record")
    for flag in REQUIRED_TRUE_FLAGS:
        if verification.get(flag) is not True:
            raise AggregateError(f"Candidate {candidate_id} has a non-clean {flag} flag")
    if verification.get("duplicate_detected") is not False:
        raise AggregateError(f"Candidate {candidate_id} has duplicate_detected set")
    for key in REQUIRED_ZERO_COUNTS:
        value = verification.get(key)
        if type(value) is not int or value != 0:
            raise AggregateError(f"Candidate {candidate_id} has nonzero or missing {key}")
    if verification.get("unavailable_api_calls") != []:
        raise AggregateError(f"Candidate {candidate_id} has unavailable API calls")
    if row.get("rejection_reasons", []) != []:
        raise AggregateError(f"Accepted candidate {candidate_id} has rejection reasons")

    review_hash = row.get("review_sha256")
    if not isinstance(review_hash, str) or not SHA256_RE.fullmatch(review_hash):
        raise AggregateError(f"Candidate {candidate_id} has no valid review_sha256 receipt")

    initial_broken_files = row.get("initial_broken_files", {})
    if not isinstance(initial_broken_files, dict) or any(
        not isinstance(name, str) or not isinstance(content, str)
        for name, content in initial_broken_files.items()
    ):
        raise AggregateError(f"Candidate {candidate_id} has invalid initial_broken_files")
    initial_error_count = verification.get("initial_broken_error_count")
    if type(initial_error_count) is not int:
        raise AggregateError(f"Candidate {candidate_id} has invalid initial_broken_error_count")
    if row.get("task_category") == "compiler_error_repair":
        if not initial_broken_files or initial_error_count <= 0:
            raise AggregateError(
                f"Repair candidate {candidate_id} needs broken files and a verified initial compiler error"
            )
    elif initial_broken_files or initial_error_count != 0:
        raise AggregateError(
            f"Synthesis candidate {candidate_id} must not declare an initial broken state"
        )

    task_family = row.get("task_family")
    if not isinstance(task_family, str) or not task_family:
        raise AggregateError(f"Candidate {candidate_id} has no task_family")

    answer_files = row.get("exact_answer_files")
    if not isinstance(answer_files, dict) or not answer_files or any(
        not isinstance(name, str) or not isinstance(content, str)
        for name, content in answer_files.items()
    ):
        raise AggregateError(f"Candidate {candidate_id} has invalid exact_answer_files")
    answer_hash = _sha256(_canonical_json(answer_files))
    if row.get("answer_sha256") != answer_hash:
        raise AggregateError(f"Candidate {candidate_id} answer_sha256 does not match its answer files")

    source_paths = row.get("source_paths")
    sha256_hashes = row.get("sha256_hashes")
    git_blob_shas = row.get("git_blob_shas")
    license_name = row.get("license")
    if (
        not isinstance(source_paths, list)
        or not source_paths
        or any(not isinstance(path, str) or not path for path in source_paths)
        or len(set(source_paths)) != len(source_paths)
        or not isinstance(sha256_hashes, dict)
        or not isinstance(git_blob_shas, dict)
        or set(sha256_hashes) != set(source_paths)
        or set(git_blob_shas) != set(source_paths)
        or not isinstance(license_name, str)
        or not license_name
    ):
        raise AggregateError(f"Candidate {candidate_id} has invalid source/license attribution")
    for source_path in source_paths:
        source_attribution = attribution.get(source_path)
        if not isinstance(source_attribution, dict):
            raise AggregateError(f"No release source attribution for {source_path}")
        if (
            source_attribution.get("sha256") != sha256_hashes.get(source_path)
            or source_attribution.get("git_blob_sha") != git_blob_shas.get(source_path)
            or source_attribution.get("license") != license_name
        ):
            raise AggregateError(
                f"Candidate {candidate_id} source/license attribution conflicts for {source_path}"
            )

    generator = _native_luna_generator(manifest, candidate_id)
    exported = dict(row)
    exported["generator"] = generator
    return exported, answer_hash, {path: attribution[path] for path in source_paths}


def _load_family_splits(path: Path) -> dict[str, str]:
    data = _read_json(path)
    families = data.get("families") if isinstance(data, dict) else None
    if not isinstance(families, list):
        raise AggregateError(f"Invalid family registry: {path}")
    result: dict[str, str] = {}
    for entry in families:
        if not isinstance(entry, dict):
            raise AggregateError(f"Invalid family registry entry in {path}")
        family = entry.get("family")
        split = entry.get("split")
        if not isinstance(family, str) or not family or split not in SPLITS:
            raise AggregateError(f"Invalid family/split entry in {path}: {entry!r}")
        if family in result and result[family] != split:
            raise AggregateError(f"Family registry assigns {family} to multiple splits")
        result[family] = split
    return result


def _read_jsonl(path: Path) -> list[Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise AggregateError(f"Cannot read split file {path}: {exc}") from exc
    rows: list[Any] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise AggregateError(f"Invalid JSONL at {path}:{line_number}: {exc}") from exc
    return rows


def _load_quarantine(path: Path | None) -> tuple[dict[str, dict[str, Any]], str | None]:
    if path is None:
        return {}, None
    path = path.expanduser().resolve(strict=True)
    data = _read_json(path)
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise AggregateError(f"Invalid quarantine manifest: {path}")
    reviewer = data.get("reviewer")
    entries = data.get("entries")
    if not isinstance(reviewer, str) or not reviewer.strip() or not isinstance(entries, list):
        raise AggregateError("Quarantine requires a reviewer and entries list")
    result: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise AggregateError("Invalid quarantine entry")
        candidate_id = entry.get("candidate_id")
        reason = entry.get("reason")
        evidence_path = entry.get("evidence_path", data.get("evidence_path"))
        evidence_sha = entry.get("evidence_sha256", data.get("evidence_sha256"))
        if (not isinstance(candidate_id, str) or not candidate_id
                or not isinstance(reason, str) or not reason.strip()
                or not isinstance(evidence_path, str) or not evidence_path
                or not isinstance(evidence_sha, str) or not SHA256_RE.fullmatch(evidence_sha)):
            raise AggregateError("Quarantine entry needs candidate_id, reason, and hashed evidence")
        evidence = (path.parent / evidence_path).resolve(strict=True)
        try:
            evidence.relative_to(path.parent)
        except ValueError as exc:
            raise AggregateError("Quarantine evidence path escapes its directory") from exc
        if not evidence.is_file() or _sha256(evidence.read_bytes()) != evidence_sha:
            raise AggregateError(f"Quarantine evidence hash mismatch: {evidence_path}")
        if candidate_id in result:
            raise AggregateError(f"Duplicate quarantine candidate ID: {candidate_id}")
        result[candidate_id] = {
            "candidate_id": candidate_id, "reason": reason.strip(),
            "evidence_path": evidence_path, "evidence_sha256": evidence_sha,
            "reviewer": reviewer,
        }
    return result, _sha256(path.read_bytes())


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _tree_hashes(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise AggregateError(f"Symlink found in export tree: {path}")
        if path.is_file():
            hashes[path.relative_to(root).as_posix()] = _sha256(path.read_bytes())
    return hashes


def _publish_atomically(output: Path, files: dict[str, bytes]) -> bool:
    """Publish staged files; return True when an identical export already exists."""
    output = output.expanduser()
    if output.is_symlink():
        raise AggregateError(f"Refusing to publish through output symlink: {output}")
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    stage = Path(tempfile.mkdtemp(prefix=f".{output.name}.staging-", dir=output.parent))
    try:
        for name, content in sorted(files.items()):
            rel = _safe_manifest_path(name)
            _write_bytes(stage.joinpath(*rel.parts), content)
        expected_hashes = _tree_hashes(stage)

        if output.exists():
            if not output.is_dir():
                raise AggregateError(f"Output path exists and is not a directory: {output}")
            if _tree_hashes(output) != expected_hashes:
                raise AggregateError(
                    f"Refusing to overwrite a different completed export at {output}"
                )
            return True

        # The staging directory is a sibling, so this rename is atomic on the
        # destination filesystem. Do not replace anything created concurrently.
        if output.exists():
            raise AggregateError(f"Output appeared during aggregation: {output}")
        os.rename(stage, output)
        return False
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def aggregate_releases(
    releases: Sequence[Path],
    output: Path = DEFAULT_OUTPUT,
    family_registry: Path = DEFAULT_FAMILY_REGISTRY,
    quarantine: Path | None = None,
) -> dict[str, Any]:
    if not releases:
        raise AggregateError("Select at least one completed release with --release")
    expected_family_splits = _load_family_splits(family_registry)
    quarantine_entries, quarantine_hash = _load_quarantine(quarantine)

    release_infos = [_load_and_verify_release(path) for path in releases]
    resolved_dirs = [item[0] for item in release_infos]
    if len(set(resolved_dirs)) != len(resolved_dirs):
        raise AggregateError("The same release was selected more than once")
    output_resolved = output.expanduser().resolve()
    for release_dir in resolved_dirs:
        try:
            output_resolved.relative_to(release_dir)
        except ValueError:
            continue
        raise AggregateError("Output cannot be inside an input release directory")

    split_rows: dict[str, list[dict[str, Any]]] = {split: [] for split in SPLITS}
    seen_ids: set[str] = set()
    family_splits: dict[str, set[str]] = {}
    all_answer_hashes: set[str] = set()
    merged_attribution: dict[str, Any] = {}
    merged_license_hashes: dict[str, str] = {}
    license_files: dict[str, bytes] = {}
    input_records: list[dict[str, Any]] = []
    quarantined_rows: list[dict[str, Any]] = []

    # Resolve and sort inputs so output remains stable regardless of CLI order.
    for release_dir, manifest, manifest_hash, file_hashes in sorted(
        release_infos, key=lambda item: str(item[0])
    ):
        attribution = _read_json(release_dir / "sources_licenses.json")
        if not isinstance(attribution, dict):
            raise AggregateError(f"Invalid sources_licenses.json in {release_dir}")
        for rel_name, expected_hash in file_hashes.items():
            if not rel_name.startswith("licenses/"):
                continue
            previous_hash = merged_license_hashes.get(rel_name)
            if previous_hash is not None and previous_hash != expected_hash:
                raise AggregateError(f"Conflicting retained license file content for {rel_name}")
            merged_license_hashes[rel_name] = expected_hash
            license_content = (release_dir / rel_name).read_bytes()
            if _sha256(license_content) != expected_hash:
                raise AggregateError(f"Retained license file changed during aggregation: {rel_name}")
            license_files[rel_name] = license_content
        for source_path, source_info in attribution.items():
            if source_path in merged_attribution and merged_attribution[source_path] != source_info:
                raise AggregateError(f"Conflicting source/license attribution for {source_path}")
            merged_attribution[source_path] = source_info

        counts = {split: 0 for split in SPLITS}
        release_answers: set[str] = set()
        for split in SPLITS:
            split_rows_raw = _read_jsonl(release_dir / f"{split}.jsonl")
            for raw in split_rows_raw:
                row, answer_hash, row_attribution = _verify_candidate(
                    raw, split, manifest, attribution
                )
                candidate_id = row["candidate_id"]
                if candidate_id in seen_ids:
                    raise AggregateError(
                        f"Candidate {candidate_id} appears in more than one selected release or split"
                    )
                seen_ids.add(candidate_id)
                if candidate_id in quarantine_entries:
                    quarantined_rows.append({**quarantine_entries[candidate_id], "row": row})
                    continue
                family = row["task_family"]
                family_splits.setdefault(family, set()).add(split)
                for source_path, source_info in row_attribution.items():
                    if merged_attribution.get(source_path) != source_info:
                        raise AggregateError(f"Conflicting attribution for {source_path}")
                split_rows[split].append(row)
                counts[split] += 1
                release_answers.add(answer_hash)
                all_answer_hashes.add(answer_hash)

        input_records.append({
            "release_path": str(release_dir),
            "manifest_sha256": manifest_hash,
            "files_sha256": file_hashes,
            "accepted_counts": counts,
            "accepted_count": sum(counts.values()),
            "unique_answer_count": len(release_answers),
        })

    unknown_quarantine_ids = set(quarantine_entries) - seen_ids
    if unknown_quarantine_ids:
        raise AggregateError(
            f"Quarantine names unknown candidate IDs: {sorted(unknown_quarantine_ids)}"
        )

    for family, splits in sorted(family_splits.items()):
        if len(splits) != 1:
            raise AggregateError(f"Task family {family} crosses splits: {sorted(splits)}")
        assigned_split = expected_family_splits.get(family)
        actual_split = next(iter(splits))
        if assigned_split is None:
            raise AggregateError(f"Task family {family} is not in the family registry")
        if assigned_split != actual_split:
            raise AggregateError(
                f"Task family {family} is assigned to {assigned_split}, not {actual_split}"
            )

    counts = {split: len(split_rows[split]) for split in SPLITS}
    for split in SPLITS:
        split_rows[split].sort(key=lambda row: row["candidate_id"])
    output_files: dict[str, bytes] = {}
    for split in SPLITS:
        output_files[f"{split}.jsonl"] = b"".join(
            _canonical_json(row) + b"\n" for row in split_rows[split]
        )
    attribution_bytes = _canonical_json(merged_attribution) + b"\n"
    output_files["sources_licenses.json"] = attribution_bytes
    output_files["quarantined.jsonl"] = b"".join(
        _canonical_json(row) + b"\n" for row in sorted(quarantined_rows, key=lambda row: row["candidate_id"])
    )
    for rel_name, license_content in sorted(license_files.items()):
        output_files[rel_name] = license_content
    registry_bytes = family_registry.expanduser().resolve().read_bytes()
    # Preserve the exact split registry used for this export. A later registry
    # expansion must not change the reproducible identity of older datasets.
    output_files["family_registry.json"] = registry_bytes
    output_manifest = {
        "schema_version": 1,
        "dataset": "luna_dataset_1800",
        "family_registry_sha256": _sha256(registry_bytes),
        "family_registry_file": "family_registry.json",
        "inputs": input_records,
        "accepted_counts": counts,
        "accepted_candidate_count": sum(counts.values()),
        "quarantined_candidate_count": len(quarantined_rows),
        "quarantine_sha256": quarantine_hash,
        "unique_answer_count": len(all_answer_hashes),
        "source_license_attribution": merged_attribution,
        "candidate_ids": sorted(seen_ids),
        "files_sha256": {
            name: _sha256(content) for name, content in sorted(output_files.items())
        },
    }
    output_files["manifest.json"] = _canonical_json(output_manifest) + b"\n"
    reused = _publish_atomically(output, output_files)
    output_manifest["output_path"] = str(output.expanduser().resolve())
    output_manifest["reused_identical_export"] = reused
    return output_manifest


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release", action="append", type=Path, required=True,
        help="completed release directory or its manifest.json (repeat for each selected release)",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--family-registry", type=Path, default=DEFAULT_FAMILY_REGISTRY)
    parser.add_argument("--quarantine", type=Path, help="optional reviewed quarantine manifest")
    args = parser.parse_args(argv)
    try:
        result = aggregate_releases(args.release, args.output, args.family_registry, args.quarantine)
    except AggregateError as exc:
        print(f"aggregate_luna_dataset: error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
