"""Export immutable, family-separated synthetic training JSONL from accepted parents."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from flipperdev.data_pipeline.pilot_dry_run import stitch_chatml_messages
from flipperdev.evaluation.held_out_benchmark import (
    HELD_OUT_TASK_FAMILIES,
    check_candidate_against_held_out_families,
)

SPLITS = ("train", "validation", "test")
_IDENTIFIER = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\b")
_C_COMMENTS = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)


class DatasetError(ValueError):
    """Input data cannot safely be exported."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_jsonl(data: bytes, path: Path) -> list[dict[str, Any]]:
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise DatasetError(f"{path}: input is not UTF-8: {exc}") from exc
    rows = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{path}:{number}: malformed JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise DatasetError(f"{path}:{number}: each JSONL row must be an object")
        rows.append(row)
    return rows


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        return _parse_jsonl(path.read_bytes(), path)
    except OSError as exc:
        raise DatasetError(f"cannot read {path}: {exc}") from exc


def _required_string(row: dict[str, Any], key: str, context: str) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise DatasetError(f"{context}: {key} must be a nonempty string")
    return value.strip()


def _answer_digest(files: dict[str, str]) -> str:
    """Hash answer text independent of paths, whitespace and C comments."""
    normalized = []
    for content in files.values():
        # These accepted parents are C apps; removing comments and whitespace catches
        # formatting/comment-only variants without pretending to be an AST detector.
        code = _C_COMMENTS.sub("", content)
        normalized.append(re.sub(r"\s+", "", code))
    return _sha256("\x00".join(sorted(normalized)).encode("utf-8"))


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return b"".join(
        (json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        for row in rows
    )


def build_dataset(instructions: list[dict[str, Any]], parents: list[dict[str, Any]],
                  instruction_path: Path, parent_path: Path) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    if not instructions:
        raise DatasetError("instruction batch must not be empty")
    parent_by_id: dict[str, dict[str, Any]] = {}
    for parent in parents:
        if not isinstance(parent, dict):
            raise DatasetError("each parent row must be an object")
        pid = _required_string(parent, "candidate_id", "parent")
        if pid in parent_by_id:
            raise DatasetError(f"duplicate parent candidate_id {pid!r}")
        parent_by_id[pid] = parent

    output: dict[str, list[dict[str, Any]]] = {split: [] for split in SPLITS}
    seen_ids: set[str] = set()
    family_split: dict[str, str] = {}
    answer_split: dict[str, str] = {}
    instruction_split: dict[str, str] = {}
    source_path_split: dict[str, str] = {}
    family_assignments: dict[str, set[str]] = defaultdict(set)

    for row_no, row in enumerate(instructions, 1):
        ctx = f"instruction row {row_no}"
        sid = _required_string(row, "synthetic_id", ctx)
        pid = _required_string(row, "parent_candidate_id", ctx)
        split = _required_string(row, "split", ctx)
        instruction = _required_string(row, "instruction", ctx)
        rationale = _required_string(row, "rationale", ctx)
        generator = row.get("generator")
        if (not isinstance(generator, dict) or generator.get("model") != "gpt-6-luna"
                or generator.get("effort") != "medium"
                or generator.get("method") != "native_agent_authored"
                or not isinstance(generator.get("session_id"), str)
                or not generator["session_id"].strip()):
            raise DatasetError(f"{ctx}: generator must include gpt-6-luna/medium/native_agent_authored and session_id")
        if split not in SPLITS:
            raise DatasetError(f"{ctx}: split must be one of {SPLITS}")
        if sid in seen_ids:
            raise DatasetError(f"duplicate synthetic_id {sid!r}")
        seen_ids.add(sid)
        parent = parent_by_id.get(pid)
        if parent is None:
            raise DatasetError(f"{ctx}: unknown parent_candidate_id {pid!r}")
        verification = parent.get("verification")
        answers = parent.get("exact_answer_files")
        if not isinstance(answers, dict) or not answers or any(
                not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
                for k, v in answers.items()):
            raise DatasetError(f"parent {pid!r}: exact_answer_files must map paths to nonempty text")
        if (parent.get("accepted") is not True or not isinstance(verification, dict)
                or verification.get("ufbt_build_ran") is not True
                or verification.get("ufbt_build_succeeded") is not True
                or not any(name.endswith(".c") for name in answers)):
            raise DatasetError(f"{ctx}: parent {pid!r} is not an accepted compiled C parent")
        family = _required_string(parent, "task_family", f"parent {pid}")
        old_split = family_split.setdefault(family, split)
        if old_split != split:
            raise DatasetError(f"family {family!r} crosses splits ({old_split}, {split})")
        family_assignments[family].add(split)

        broken = parent.get("initial_broken_files", {})
        if not isinstance(broken, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in broken.items()):
            raise DatasetError(f"parent {pid!r}: initial_broken_files must map paths to text")
        source_paths = parent.get("source_paths")
        if not isinstance(source_paths, list) or not source_paths or any(not isinstance(p, str) or not p.strip() for p in source_paths):
            raise DatasetError(f"parent {pid!r}: source_paths must be a nonempty list of nonempty strings")
        hashes = parent.get("sha256_hashes")
        if not isinstance(hashes, dict) or any(
                not isinstance(hashes.get(path), str) or not hashes[path].strip() for path in source_paths):
            raise DatasetError(f"parent {pid!r}: sha256_hashes must contain a nonempty hash for every source path")
        for source_path in source_paths:
            old_path_split = source_path_split.setdefault(source_path, split)
            if old_path_split != split:
                raise DatasetError(f"source path {source_path!r} crosses splits ({old_path_split}, {split})")
        paths = source_paths + list(answers) + list(broken)
        text_to_scan = "\n".join([instruction, rationale, *answers.values(), *broken.values()])
        symbols = set(_IDENTIFIER.findall(text_to_scan))
        clean, reasons = check_candidate_against_held_out_families(family, paths, sorted(symbols))
        # The shared checker intentionally tolerates isolated reserved symbols; this
        # exporter treats any such symbol in the complete prompt/answer as a block.
        reserved = sorted(symbols.intersection(
            symbol for info in HELD_OUT_TASK_FAMILIES.values() for symbol in info["reserved_symbols"]
        ))
        if not clean or reserved:
            raise DatasetError(f"parent {pid!r} or row {sid!r} overlaps held-out material: {reasons}; identifiers={reserved}")

        answer_hash = _answer_digest(answers)
        if answer_hash in answer_split and answer_split[answer_hash] != split:
            raise DatasetError(f"normalized identical answer content crosses splits for {pid!r}")
        answer_split[answer_hash] = split
        normalized_instruction = " ".join(instruction.casefold().split())
        if normalized_instruction in instruction_split and instruction_split[normalized_instruction] != split:
            raise DatasetError(f"identical normalized instruction crosses splits for {sid!r}")
        instruction_split[normalized_instruction] = split

        messages = stitch_chatml_messages(instruction, rationale, answers, broken or None)
        output[split].append({
            "synthetic_id": sid,
            "parent_candidate_id": pid,
            "split": split,
            "task_family": family,
            "messages": messages,
            "metadata": {
                "source_paths": sorted(source_paths),
                "source_repo": _required_string(parent, "source_repo", f"parent {pid}"),
                "repo_key": _required_string(parent, "repo_key", f"parent {pid}"),
                "revision": _required_string(parent, "git_commit", f"parent {pid}"),
                "license": _required_string(parent, "license", f"parent {pid}"),
                "source_sha256": dict(sorted((parent.get("sha256_hashes") or {}).items())),
                "git_blob_shas": dict(sorted((parent.get("git_blob_shas") or {}).items())),
                "pin_version": parent.get("pin_version"),
                "family": family,
                "generator": dict(generator),
                "code_hash": answer_hash,
                "inherited_verification": {
                    **verification,
                    "fresh_validation": False,
                    "source_parent_candidate_id": pid,
                },
            },
        })

    for split in SPLITS:
        output[split].sort(key=lambda r: r["synthetic_id"])
    manifest = {
        "format": "flipperdev_synthetic_dataset_v1",
        "input_paths": {"instructions": str(instruction_path), "parents": str(parent_path)},
        "counts": {split: len(output[split]) for split in SPLITS},
        "family_assignments": {family: sorted(splits) for family, splits in sorted(family_assignments.items())},
        "limitations": [
            "Verification is inherited from the accepted parent; exported instructions and messages were not freshly compiled.",
            "Duplicate detection covers normalized identical instructions and answer text with C comments/whitespace removed; semantic or AST near-duplicates are not detected.",
            "Held-out checks use the repository blocklist and identifier scan, which cannot establish full semantic non-contamination.",
        ],
    }
    return output, manifest


def export_dataset(instructions_path: Path, parents_path: Path, output_dir: Path) -> None:
    instruction_bytes = instructions_path.read_bytes()
    parent_bytes = parents_path.read_bytes()
    instructions = _parse_jsonl(instruction_bytes, instructions_path)
    parents = _parse_jsonl(parent_bytes, parents_path)
    output, manifest = build_dataset(instructions, parents, instructions_path, parents_path)
    try:
        output_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise DatasetError(f"output directory already exists; refusing to overwrite: {output_dir}") from exc
    manifest["input_sha256"] = {
        "instructions": _sha256(instruction_bytes),
        "parents": _sha256(parent_bytes),
    }
    manifest["output_sha256"] = {}
    for split in SPLITS:
        data = _jsonl_bytes(output[split])
        filename = f"{split}.jsonl"
        (output_dir / filename).write_bytes(data)
        manifest["output_sha256"][filename] = _sha256(data)
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instructions", type=Path, required=True)
    parser.add_argument("--parents", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        export_dataset(args.instructions, args.parents, args.output_dir)
    except (DatasetError, OSError) as exc:
        print(f"synthetic dataset export failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
