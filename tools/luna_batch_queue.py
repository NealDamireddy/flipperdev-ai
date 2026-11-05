#!/usr/bin/env python3
"""Stage reviewed candidate inputs and publish completed Luna releases."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any, Sequence

import aggregate_luna_dataset as aggregate

REPO_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = REPO_ROOT / "data/luna_dataset_1800"
DEFAULT_PROGRESS = DATASET_ROOT / "progress.json"
DEFAULT_REGISTRY = DATASET_ROOT / "family_registry.json"
DEFAULT_FIRMWARE_PIN = REPO_ROOT / "configs/firmware_pin.yaml"
LEGACY_EXPORTS = (
    REPO_ROOT / "data/synthetic_pilot_v1/export",
    REPO_ROOT / "data/synthetic_batch_v2/revision2/export",
)
SESSION_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
BATCH_RE = re.compile(r"^batch_[0-9]{3,}$")


class QueueError(ValueError):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True).encode("utf-8") + b"\n"


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise QueueError(f"cannot read JSON {path}: {exc}") from exc


def _load_rows(path: Path) -> tuple[list[dict[str, Any]], bytes]:
    try:
        raw = path.expanduser().resolve(strict=True).read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise QueueError(f"cannot read candidate JSONL {path}: {exc}") from exc
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise QueueError(f"invalid JSONL at {path}:{line_no}: {exc}") from exc
        if not isinstance(row, dict):
            raise QueueError(f"candidate at {path}:{line_no} is not an object")
        rows.append(row)
    if not rows:
        raise QueueError(f"candidate file is empty: {path}")
    return rows, raw


def _seed(row: dict[str, Any]) -> dict[str, Any]:
    seed = row.get("seed")
    return seed if isinstance(seed, dict) else row


def _candidate_id(row: dict[str, Any]) -> str:
    seed = _seed(row)
    cid = seed.get("candidate_id") or row.get("candidate_id") or row.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise QueueError("candidate row is missing candidate_id")
    if row.get("id") and row.get("id") != cid:
        raise QueueError(f"candidate id fields disagree: {cid!r} vs {row['id']!r}")
    return cid


def _read_family_registry(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, set[str]], bytes]:
    data = _read_json(path)
    families = data.get("families") if isinstance(data, dict) else None
    if not isinstance(families, list):
        raise QueueError(f"invalid family registry: {path}")
    by_name: dict[str, dict[str, Any]] = {}
    source_splits: dict[str, set[str]] = {}
    for item in families:
        if not isinstance(item, dict):
            raise QueueError("family registry has a malformed entry")
        name, split, sources = item.get("family"), item.get("split"), item.get("sources")
        if not isinstance(name, str) or split not in {"train", "validation", "test"}:
            raise QueueError(f"invalid family/split entry: {item!r}")
        if not isinstance(sources, list) or not sources or any(not isinstance(s, str) for s in sources):
            raise QueueError(f"family {name} has invalid source list")
        if name in by_name:
            raise QueueError(f"duplicate family registration: {name}")
        by_name[name] = item
        for source in sources:
            source_splits.setdefault(source, set()).add(split)
    return by_name, source_splits, path.read_bytes()


def _corpus_sources(path: Path) -> dict[str, dict[str, Any]]:
    result = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise QueueError(f"cannot read corpus manifest {path}: {exc}") from exc
    for line in lines:
        if not line.strip():
            continue
        row = json.loads(line)
        result[row["source_path"]] = row
    return result


def _release_path(dataset_root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (dataset_root / path).resolve()


def _source_bindings_from_prior(paths: Sequence[Path]) -> dict[str, set[str]]:
    bindings: dict[str, set[str]] = {}
    for root in paths:
        # Completed releases are already hash-checked by their caller. Legacy
        # exports have no shared schema, so read only their split JSONL rows.
        for split in ("train", "validation", "test"):
            jsonl = root / f"{split}.jsonl"
            if not jsonl.is_file():
                continue
            for row in aggregate._read_jsonl(jsonl):
                row_split = row.get("split", split)
                if row_split not in {"train", "validation", "test"}:
                    continue
                metadata = row.get("metadata", {})
                sources = row.get("source_paths")
                if not isinstance(sources, list) and isinstance(metadata, dict):
                    sources = metadata.get("source_paths")
                if not isinstance(sources, list):
                    continue
                for source in sources:
                    if isinstance(source, str) and source:
                        bindings.setdefault(source, set()).add(row_split)
    return bindings


def _release_batch_id(release: Path) -> str:
    for part in release.parts:
        if BATCH_RE.fullmatch(part):
            return part
    raise QueueError(f"release path does not identify a batch_NNN directory: {release}")


def _release_candidate_counts(release: Path) -> dict[str, int]:
    release_dir, manifest, _, files = aggregate._load_and_verify_release(release)
    accepted_count = sum(
        len(aggregate._read_jsonl(release_dir / f"{split}.jsonl"))
        for split in ("train", "validation", "test")
    )
    candidate_count = len(manifest["candidate_ids"])
    rejected_count = candidate_count - accepted_count
    if rejected_count < 0:
        raise QueueError(f"release candidate count is smaller than its accepted rows: {release_dir}")
    if "rejected.jsonl" in files:
        recorded_rejected = len(aggregate._read_jsonl(release_dir / "rejected.jsonl"))
        if recorded_rejected != rejected_count:
            raise QueueError(f"release rejected.jsonl count conflicts with manifest IDs: {release_dir}")
    return {"candidate_count": candidate_count, "accepted_count": accepted_count, "rejected_count": rejected_count}


def _relative_or_absolute(path: Path, base: Path) -> str:
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def stage(
    batch_dir: Path,
    candidate_files: Sequence[Path],
    progress_path: Path = DEFAULT_PROGRESS,
    *,
    dataset_root: Path = DATASET_ROOT,
    registry_path: Path = DEFAULT_REGISTRY,
    firmware_pin: Path = DEFAULT_FIRMWARE_PIN,
    legacy_exports: Sequence[Path] = LEGACY_EXPORTS,
    revision: str | None = None,
) -> dict[str, Any]:
    if not candidate_files:
        raise QueueError("provide at least one --candidate-file")
    batch_dir = batch_dir.expanduser().resolve()
    if revision:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", revision) or revision in {".", ".."}:
            raise QueueError(f"invalid revision name: {revision!r}")
        batch_dir = batch_dir / revision
    progress_path = progress_path.expanduser().resolve(strict=True)
    progress = _read_json(progress_path)
    if not isinstance(progress, dict):
        raise QueueError("progress file must contain an object")
    family_map, source_splits, registry_bytes = _read_family_registry(registry_path)
    corpus = _corpus_sources(REPO_ROOT / "data/corpus/manifest.jsonl")
    firmware_pin = firmware_pin.expanduser().resolve(strict=True)
    pinned_commit = expected_pin_commit(firmware_pin)

    selected_releases = progress.get("completed_releases", [])
    if not isinstance(selected_releases, list) or any(not isinstance(p, str) for p in selected_releases):
        raise QueueError("progress completed_releases must be a list of paths")
    batch_name = next((part for part in batch_dir.parts if BATCH_RE.fullmatch(part)), None)
    prior_paths = [_release_path(dataset_root, value) for value in selected_releases]
    if batch_name:
        prior_paths = [p for p in prior_paths if _release_batch_id(p) != batch_name]
    for path in prior_paths:
        aggregate._load_and_verify_release(path)
    all_prior_sources = [*prior_paths, *(p.expanduser().resolve() for p in legacy_exports)]
    prior_source_splits = _source_bindings_from_prior(all_prior_sources)
    known_source_splits = {source: set(splits) for source, splits in source_splits.items()}
    for source, splits in prior_source_splits.items():
        known_source_splits.setdefault(source, set()).update(splits)

    rows: list[dict[str, Any]] = []
    input_records = []
    ids: set[str] = set()
    for candidate_file in candidate_files:
        source = candidate_file.expanduser().resolve(strict=True)
        file_rows, raw = _load_rows(source)
        input_records.append({"path": str(source), "sha256": _sha(raw), "row_count": len(file_rows)})
        rows.extend(file_rows)
    for row in rows:
        seed = _seed(row)
        cid = _candidate_id(row)
        if cid in ids:
            raise QueueError(f"duplicate candidate ID in staged inputs: {cid}")
        ids.add(cid)
        generator = row.get("generator") or seed.get("generator")
        try:
            aggregate.validate_native_generator(generator, cid)
        except aggregate.AggregateError as exc:
            raise QueueError(str(exc)) from exc
        if not SESSION_RE.fullmatch(generator["session_id"]):
            raise QueueError(f"candidate {cid} has invalid author session")
        if generator.get("model") == "gpt-6.1-sol":
            parent = generator["revision_of"]
            matches = []
            for selected_path in selected_releases:
                selected = _release_path(dataset_root, selected_path)
                _, manifest, _, _ = aggregate._load_and_verify_release(selected)
                for split_name in aggregate.SPLITS:
                    for old in aggregate._read_jsonl(selected / f"{split_name}.jsonl"):
                        if old["candidate_id"] == cid:
                            matches.append((old, aggregate._native_luna_generator(manifest, cid)))
            if (len(matches) != 1 or matches[0][0]["answer_sha256"] != parent["answer_sha256"]
                or matches[0][1] != parent["generator"]):
                raise QueueError(f"candidate {cid} repair parent does not match selected release")
        if seed.get("origin_type") != "pinned_corpus" or seed.get("git_commit") != pinned_commit:
            raise QueueError(f"candidate {cid} is not bound to the pinned corpus commit")
        family = seed.get("task_family")
        split = row.get("split", seed.get("split"))
        if not isinstance(family, str) or family not in family_map:
            raise QueueError(f"candidate {cid} has unregistered task family {family!r}")
        expected = family_map[family]
        if split != expected["split"]:
            raise QueueError(f"candidate {cid} split {split!r} conflicts with registry {expected['split']!r}")
        source_paths = seed.get("source_paths")
        hashes = seed.get("sha256_hashes")
        blobs = seed.get("git_blob_shas")
        if (not isinstance(source_paths, list) or not source_paths or len(source_paths) != len(set(source_paths))
            or not isinstance(hashes, dict) or not isinstance(blobs, dict)
            or set(hashes) != set(source_paths) or set(blobs) != set(source_paths)):
            raise QueueError(f"candidate {cid} has incomplete source/hash bindings")
        if not set(source_paths).intersection(expected["sources"]):
            raise QueueError(f"candidate {cid} source paths do not bind to its registered family")
        for source in source_paths:
            opposite = known_source_splits.get(source, set()) - {split}
            if opposite:
                raise QueueError(f"candidate {cid} targets {source} registered to opposite split(s) {sorted(opposite)}")
            if source not in known_source_splits:
                raise QueueError(f"candidate {cid} targets source not registered or present in selected prior exports: {source}")
            source_record = corpus.get(source)
            if not source_record:
                raise QueueError(f"candidate {cid} source is absent from pinned corpus: {source}")
            if (source_record.get("git_commit") != pinned_commit
                or source_record.get("validation_status") != "authoritative_pinned"):
                raise QueueError(f"candidate {cid} source is not from the frozen firmware commit: {source}")
            if (source_record.get("sha256") != hashes[source] or source_record.get("git_blob_sha") != blobs[source]
                or source_record.get("license") != seed.get("license")):
                raise QueueError(f"candidate {cid} source hash/license mismatch: {source}")
            source_file = REPO_ROOT / "Momentum-Firmware" / source
            if not source_file.is_file() or _sha(source_file.read_bytes()) != hashes[source]:
                raise QueueError(f"candidate {cid} source differs from the pinned checkout: {source}")

    prior_ids: set[str] = set()
    for release in prior_paths:
        _, manifest, _, _ = aggregate._load_and_verify_release(release)
        prior_ids.update(manifest["candidate_ids"])
    overlap = ids & prior_ids
    if overlap:
        raise QueueError(f"staged IDs already appear in selected prior releases: {sorted(overlap)}")

    combined = b"".join(_canonical(row) + b"\n" for row in rows)
    assignment_rows = []
    for row in rows:
        seed = _seed(row)
        fam = family_map[seed["task_family"]]
        assignment_rows.append({
            "candidate_id": _candidate_id(row),
            "family": seed["task_family"],
            "split": row.get("split", seed.get("split")),
            "sources": seed["source_paths"],
            "behavior": seed.get("developer_prompt", ""),
        })
    assignment_bytes = _json_bytes({"batch_id": batch_name or batch_dir.name, "families": assignment_rows})
    prior_exports = [*legacy_exports, *prior_paths]
    config = {
        "schema_version": 1,
        "assignment": "assignment.json",
        "generation": {"mode": "replay", "candidates": "candidates.jsonl"},
        "reviews": "reviews.jsonl",
        "prior_exports": [os.path.relpath(p.resolve(), batch_dir) for p in prior_exports],
        "firmware_pin": os.path.relpath(firmware_pin, batch_dir),
    }
    config_bytes = _json_bytes(config)
    stage_manifest = {
        "schema_version": 1,
        "candidate_inputs": input_records,
        "registry_sha256": _sha(registry_bytes),
        "combined_candidates_sha256": _sha(combined),
        "assignment_sha256": _sha(assignment_bytes),
        "config_sha256": _sha(config_bytes),
        "prior_release_manifests": [aggregate._load_and_verify_release(p)[2] for p in prior_paths],
    }
    stage_manifest_bytes = _json_bytes(stage_manifest)
    expected_files = {
        "candidates.jsonl": combined,
        "assignment.json": assignment_bytes,
        "config.json": config_bytes,
        "stage_manifest.json": stage_manifest_bytes,
    }
    if batch_dir.exists():
        sidecar = batch_dir / "stage_manifest.json"
        if sidecar.exists():
            existing = _read_json(sidecar)
            existing_files_match = all(
                (batch_dir / name).is_file() and (batch_dir / name).read_bytes() == content
                for name, content in expected_files.items()
            )
            if existing != stage_manifest or not existing_files_match:
                raise QueueError(f"staged inputs/config differ at {batch_dir}; use --revision")
            return {"staged": False, "reused_identical_stage": True, "stage_dir": str(batch_dir), "run_dir": str(batch_dir / "run"), "candidate_count": len(rows)}
        if any((batch_dir / name).exists() for name in expected_files):
            raise QueueError(f"staged files already exist without a matching stage manifest at {batch_dir}; use --revision")
    batch_dir.mkdir(parents=True, exist_ok=True)
    for name, content in expected_files.items():
        _atomic_write(batch_dir / name, content)
    return {"staged": True, "reused_identical_stage": False, "stage_dir": str(batch_dir), "run_dir": str(batch_dir / "run"), "candidate_count": len(rows), "candidate_ids": sorted(ids)}


def expected_pin_commit(pin_path: Path) -> str:
    # The pin file is YAML, but its fixed commit line is intentionally parsed
    # without a YAML dependency so this queue helper remains stdlib-only.
    text = pin_path.read_text(encoding="utf-8")
    match = re.search(r"(?m)^\s*git_commit:\s*['\"]?([0-9a-f]{40})", text)
    if not match:
        raise QueueError(f"could not find Momentum git_commit in pin file {pin_path}")
    return match.group(1)


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def publish(
    release: Path | Sequence[Path],
    quarantine: Path | None = None,
    progress_path: Path = DEFAULT_PROGRESS,
    *,
    dataset_root: Path = DATASET_ROOT,
    registry_path: Path = DEFAULT_REGISTRY,
) -> dict[str, Any]:
    progress_path = progress_path.expanduser().resolve(strict=True)
    dataset_root = dataset_root.expanduser().resolve()
    progress_before = progress_path.read_bytes()
    progress = _read_json(progress_path)
    if not isinstance(progress, dict):
        raise QueueError("progress file must contain an object")
    if quarantine is None:
        current = progress.get("quarantine")
        if isinstance(current, str) and current:
            qpath = Path(current).expanduser()
            quarantine = qpath if qpath.is_absolute() else dataset_root / qpath
    elif not quarantine.is_absolute():
        quarantine = REPO_ROOT / quarantine
    quarantine = quarantine.expanduser().resolve(strict=True) if quarantine else None

    requested_releases = [release] if isinstance(release, Path) else list(release)
    if not requested_releases:
        raise QueueError("provide at least one completed release")
    new_releases = [path.expanduser().resolve(strict=True) for path in requested_releases]
    replacement_by_batch: dict[str, Path] = {}
    for new_release in new_releases:
        aggregate._load_and_verify_release(new_release)
        batch_id = _release_batch_id(new_release)
        if batch_id in replacement_by_batch:
            raise QueueError(f"more than one incoming release names the same batch: {batch_id}")
        replacement_by_batch[batch_id] = new_release
    current_values = progress.get("completed_releases", [])
    if not isinstance(current_values, list) or any(not isinstance(p, str) for p in current_values):
        raise QueueError("progress completed_releases must be a list of paths")
    current_paths = [_release_path(dataset_root, value) for value in current_values]
    seen_replacements: set[str] = set()
    selected: list[Path] = []
    for path in current_paths:
        current_batch = _release_batch_id(path)
        replacement = replacement_by_batch.get(current_batch)
        if replacement is None:
            selected.append(path)
        elif current_batch not in seen_replacements:
            selected.append(replacement)
            seen_replacements.add(current_batch)
    for batch_id, replacement in replacement_by_batch.items():
        if batch_id not in seen_replacements:
            selected.append(replacement)

    release_hashes = []
    for path in selected:
        _, _, manifest_hash, _ = aggregate._load_and_verify_release(path)
        release_hashes.append({"path": _relative_or_absolute(path, dataset_root), "manifest_sha256": manifest_hash})
    registry_bytes = registry_path.expanduser().resolve(strict=True).read_bytes()
    quarantine_hash = _sha(quarantine.read_bytes()) if quarantine else None
    identity = {
        "schema_version": 1,
        "selected_releases": sorted(release_hashes, key=lambda item: item["path"]),
        "family_registry_sha256": _sha(registry_bytes),
        "quarantine_sha256": quarantine_hash,
    }
    token = _sha(_canonical(identity))[:16]
    output = dataset_root / f"export_auto_{token}"

    # All release/quarantine validation and aggregation happen before the
    # progress update. A failure leaves the progress file byte-identical.
    result = aggregate.aggregate_releases(selected, output, registry_path, quarantine)
    output_manifest_path = output / "manifest.json"
    output_manifest_hash = _sha(output_manifest_path.read_bytes())
    new_progress = dict(progress)
    new_release_rejected = sum(_release_candidate_counts(path)["rejected_count"] for path in new_releases)
    new_releases = [_relative_or_absolute(path, dataset_root) for path in selected]
    counts = result["accepted_counts"]
    accepted = result["accepted_candidate_count"]
    release_counts = [_release_candidate_counts(path) for path in selected]
    selected_candidate_count = sum(item["candidate_count"] for item in release_counts)
    selected_rejected_count = sum(item["rejected_count"] for item in release_counts)
    new_progress.update({
        "accepted": accepted,
        "remaining": max(0, int(progress.get("target", 1800)) - accepted),
        "accepted_splits": counts,
        "candidate_count": selected_candidate_count,
        "selected_candidate_count": selected_candidate_count,
        "rejected_candidate_count": selected_rejected_count,
        "current_release_rejected": new_release_rejected,
        "quality_quarantined": result["quarantined_candidate_count"],
        "omitted": result["quarantined_candidate_count"],
        "unique_answer_count": result["unique_answer_count"],
        "completed_releases": new_releases,
        "current_selected_releases": new_releases,
        "export": output.name,
        "export_manifest_sha256": output_manifest_hash,
        "export_files_sha256": result["files_sha256"],
        "family_registry_sha256": result["family_registry_sha256"],
        "quarantine_sha256": result["quarantine_sha256"],
        "selected_release_manifests": release_hashes,
    })
    if quarantine:
        new_progress["quarantine"] = _relative_or_absolute(quarantine, dataset_root)
    if progress_path.read_bytes() != progress_before:
        raise QueueError("progress file changed during publication; preserving concurrent update")
    _atomic_write(progress_path, _json_bytes(new_progress))
    return {
        "published": True,
        "output": str(output),
        "output_manifest_sha256": output_manifest_hash,
        "reused_identical_export": result.get("reused_identical_export", False),
        "accepted_candidate_count": accepted,
        "accepted_counts": counts,
        "unique_answer_count": result["unique_answer_count"],
        "selected_releases": new_releases,
        "quarantine_sha256": result["quarantine_sha256"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    stage_p = sub.add_parser("stage", help="stage author JSONL for independent verification")
    stage_p.add_argument("--batch-dir", type=Path, required=True)
    stage_p.add_argument("--candidate-file", action="append", type=Path, required=True)
    stage_p.add_argument("--revision")
    stage_p.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS)
    publish_p = sub.add_parser("publish", help="aggregate a completed release and update progress")
    publish_p.add_argument("--release", type=Path, action="append", required=True,
                           help="completed release directory or manifest.json (repeat for atomic multi-batch publication)")
    publish_p.add_argument("--quarantine", type=Path)
    publish_p.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS)
    args = parser.parse_args(argv)
    try:
        if args.command == "stage":
            result = stage(args.batch_dir, args.candidate_file, args.progress, revision=args.revision)
        else:
            result = publish(args.release, args.quarantine, args.progress)
    except (QueueError, aggregate.AggregateError, OSError, ValueError) as exc:
        print(f"luna_batch_queue: error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
