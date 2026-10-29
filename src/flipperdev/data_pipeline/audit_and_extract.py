"""Build the version-pinned, provenance-tracked corpus manifest (Milestone 1, AC 1.2/1.3).

Design choices worth knowing:

* **Content comes from git objects at the pinned commit**, via ``git ls-tree`` +
  ``git cat-file --batch``, never from the working tree. A dirty or checked-out-
  elsewhere working tree therefore cannot corrupt provenance; we only require
  that the pinned commit object exists locally.
* The manifest stores **metadata only** (paths, hashes, licenses, types). File
  bodies are recoverable from git by ``git_blob_sha``; downstream chunkers read
  them the same way.
* Output is deterministic: records are sorted, and ``content_digest`` in the
  summary hashes every record except the run timestamp, so two runs against
  the same pin must produce the same digest.

Usage::

    uv run flipperdev-audit                # writes data/corpus/*
    uv run flipperdev-audit --out /tmp/x   # custom output dir
"""

from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from flipperdev.config import (
    PROJECT_ROOT,
    CorpusFilter,
    FirmwarePin,
    RepoFilter,
    RepoPin,
    load_corpus_filter,
    load_firmware_pin,
)
from flipperdev.data_pipeline.corpus_filter import (
    LANGUAGE_BY_EXT,
    Decision,
    classify,
    decide_content,
    decide_path,
    extension_of,
)
from flipperdev.data_pipeline.fam_parser import AppManifest, FamParseError, parse_fam_source

DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "corpus"
MANIFEST_SCHEMA_VERSION = 1


class CorpusRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    record_id: str
    source_repo: str
    repo_key: str
    source_path: str
    source_url: str
    git_commit: str
    git_blob_sha: str
    firmware_flavor: str
    source_type: str
    language: str
    bucket: str
    app_dir: str | None
    size_bytes: int
    line_count: int
    sha256: str
    utf8_valid: bool
    license: str
    license_basis: str
    copyright_notice: str | None
    validation_status: str
    pin_version: int
    ingested_at: str


# --- git plumbing ---------------------------------------------------------------


class GitError(RuntimeError):
    pass


def _git(repo: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed in {repo}: {proc.stderr.decode(errors='replace')}")
    return proc.stdout


@dataclass(frozen=True)
class TreeEntry:
    mode: str
    obj_type: str  # "blob" | "commit" (submodule gitlink) | ...
    sha: str
    size: int  # -1 for non-blobs
    path: str


def list_tree(repo: Path, commit: str) -> list[TreeEntry]:
    out = _git(repo, "ls-tree", "-r", "-l", "-z", "--full-tree", commit)
    entries = []
    for raw in out.split(b"\x00"):
        if not raw:
            continue
        meta, path = raw.split(b"\t", 1)
        mode, obj_type, sha, size = meta.decode().split()
        entries.append(
            TreeEntry(mode, obj_type, sha, int(size) if size != "-" else -1, path.decode("utf-8"))
        )
    return entries


def read_blobs(repo: Path, shas: list[str]) -> dict[str, bytes]:
    """Read many blobs in one ``git cat-file --batch`` call."""
    if not shas:
        return {}
    out = _git(repo, "cat-file", "--batch", input_bytes=("\n".join(shas) + "\n").encode())
    blobs: dict[str, bytes] = {}
    pos = 0
    for sha in shas:
        nl = out.index(b"\n", pos)
        header = out[pos:nl].decode().split()
        if len(header) != 3 or header[0] != sha or header[1] != "blob":
            raise GitError(f"unexpected cat-file header for {sha}: {header}")
        size = int(header[2])
        start = nl + 1
        blobs[sha] = out[start : start + size]
        pos = start + size + 1  # trailing LF
    return blobs


def verify_commit_present(repo: Path, commit: str) -> None:
    if not repo.is_dir():
        raise GitError(f"firmware checkout not found: {repo}")
    obj_type = _git(repo, "cat-file", "-t", commit).decode().strip()
    if obj_type != "commit":
        raise GitError(f"{commit} in {repo} is a {obj_type}, expected commit")


def head_commit(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").decode().strip()


# --- license detection ------------------------------------------------------------

_SPDX_RE = re.compile(rb"SPDX-License-Identifier:\s*([A-Za-z0-9.\-+ ()]+)")
_COPYRIGHT_RE = re.compile(rb"Copyright\s*(?:\(c\)|\xc2\xa9)?\s*[^\n*]{0,120}", re.IGNORECASE)
_FIRST_PARTY_HINTS = (b"flipper devices", b"flipperdevices", b"momentum", b"next-flip")


def detect_license(content: bytes, default: str) -> tuple[str, str, str | None]:
    """Return ``(license, basis, copyright_notice)`` from the file header.

    Conservative by design: a non-Flipper copyright header without an SPDX tag
    is marked ``NEEDS_REVIEW`` rather than silently assumed to be GPL-3.0.
    """
    head = content[:2048]
    spdx = _SPDX_RE.search(head)
    cr = _COPYRIGHT_RE.search(head)
    notice = cr.group(0).decode("utf-8", errors="replace").strip() if cr else None
    if spdx:
        return spdx.group(1).decode().strip(), "spdx_header", notice
    if cr and not any(h in cr.group(0).lower() for h in _FIRST_PARTY_HINTS):
        return "NEEDS_REVIEW", "third_party_copyright_header", notice
    return default, "repository_LICENSE", notice


# --- manifest construction ---------------------------------------------------------


def _nearest_app_dir(path: str, app_dirs: set[str]) -> str | None:
    d = posixpath.dirname(path)
    while d:
        if d in app_dirs:
            return d
        d = posixpath.dirname(d)
    return None


def _source_url(pin: RepoPin, path: str) -> str:
    return f"{pin.remote}/blob/{pin.git_commit}/{path}"


@dataclass
class RepoScan:
    pin: RepoPin
    included: list[tuple[TreeEntry, bytes]]
    decisions: Counter
    head_matches_pin: bool


def scan_repo(
    pin: RepoPin,
    repo_filter: RepoFilter,
    rules: CorpusFilter,
    root: Path,
    only_paths_missing_from: set[str] | None = None,
) -> RepoScan:
    repo = pin.resolve_path(root)
    verify_commit_present(repo, pin.git_commit)
    decisions: Counter = Counter()
    candidates: list[TreeEntry] = []

    for entry in list_tree(repo, pin.git_commit):
        if entry.obj_type == "commit":
            # Only count gitlinks that sit inside our include scope.
            if any(entry.path.startswith(p) for p in repo_filter.include_prefixes):
                decisions[Decision.SUBMODULE_GITLINK.value] += 1
            continue
        if entry.obj_type != "blob":
            continue
        d = decide_path(entry.path, entry.size, repo_filter, rules)
        if d.included and only_paths_missing_from is not None and entry.path in only_paths_missing_from:
            d_value = Decision.NOT_MISSING_FROM_PRIMARY.value
            decisions[d_value] += 1
            continue
        if d.decision is Decision.NOT_IN_INCLUDE_SCOPE:
            continue  # don't bloat stats with the whole rest of the repo
        decisions[d.decision.value] += 1
        if d.included:
            candidates.append(entry)

    blobs = read_blobs(repo, [e.sha for e in candidates])
    included = []
    for entry in candidates:
        content = blobs[entry.sha]
        cd = decide_content(content)
        if not cd.included:
            decisions[Decision.INCLUDED.value] -= 1
            decisions[cd.decision.value] += 1
            continue
        included.append((entry, content))

    return RepoScan(pin, included, decisions, head_commit(repo) == pin.git_commit)


def build_records(scans: list[RepoScan], pin_version: int, ingested_at: str) -> list[CorpusRecord]:
    records: list[CorpusRecord] = []
    for scan in scans:
        app_dirs = {
            posixpath.dirname(e.path) for e, _ in scan.included if posixpath.basename(e.path) == "application.fam"
        }
        for entry, content in scan.included:
            source_type, bucket = classify(entry.path)
            lic, basis, notice = detect_license(content, scan.pin.license_default)
            try:
                content.decode("utf-8")
                utf8_ok = True
            except UnicodeDecodeError:
                utf8_ok = False
            records.append(
                CorpusRecord(
                    record_id=f"{scan.pin.repo_key}@{scan.pin.git_commit[:8]}:{entry.path}",
                    source_repo=scan.pin.local_path,
                    repo_key=scan.pin.repo_key,
                    source_path=entry.path,
                    source_url=_source_url(scan.pin, entry.path),
                    git_commit=scan.pin.git_commit,
                    git_blob_sha=entry.sha,
                    firmware_flavor=scan.pin.repo_key,
                    source_type=source_type,
                    language=LANGUAGE_BY_EXT.get(extension_of(entry.path), "unknown"),
                    bucket=bucket,
                    app_dir=_nearest_app_dir(entry.path, app_dirs) if entry.path.startswith("applications/") else None,
                    size_bytes=len(content),
                    line_count=content.count(b"\n") + (0 if content.endswith(b"\n") or not content else 1),
                    sha256=hashlib.sha256(content).hexdigest(),
                    utf8_valid=utf8_ok,
                    license=lic,
                    license_basis=basis,
                    copyright_notice=notice,
                    validation_status="authoritative_pinned",
                    pin_version=pin_version,
                    ingested_at=ingested_at,
                )
            )
    records.sort(key=lambda r: (r.repo_key, r.source_path))
    return records


def parse_app_manifests(scan: RepoScan) -> tuple[list[AppManifest], list[str]]:
    apps: list[AppManifest] = []
    errors: list[str] = []
    for entry, content in scan.included:
        if posixpath.basename(entry.path) != "application.fam":
            continue
        try:
            apps.extend(parse_fam_source(content.decode("utf-8"), entry.path))
        except (FamParseError, UnicodeDecodeError) as exc:
            errors.append(str(exc))
    apps.sort(key=lambda a: (a.manifest_path, a.lineno))
    return apps, errors


def content_digest(records: list[CorpusRecord]) -> str:
    h = hashlib.sha256()
    for r in records:
        h.update(json.dumps(r.model_dump(exclude={"ingested_at"}), sort_keys=True).encode())
        h.update(b"\n")
    return h.hexdigest()


@dataclass
class AuditResult:
    records: list[CorpusRecord]
    apps: list[AppManifest]
    fam_errors: list[str]
    summary: dict


def run_audit(
    pin: FirmwarePin | None = None,
    rules: CorpusFilter | None = None,
    root: Path = PROJECT_ROOT,
    ingested_at: str | None = None,
) -> AuditResult:
    pin = pin or load_firmware_pin()
    rules = rules or load_corpus_filter()
    ingested_at = ingested_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    mntm = scan_repo(pin.momentum, rules.momentum, rules, root)
    primary_paths = {e.path for e, _ in mntm.included}
    # For backfill we compare against *all* tracked Momentum paths, not just included
    # ones, so a doc Momentum deliberately excluded is not resurrected from OFW.
    all_mntm_paths = {e.path for e in list_tree(pin.momentum.resolve_path(root), pin.momentum.git_commit)}
    ofw = scan_repo(pin.ofw, rules.ofw, rules, root, only_paths_missing_from=all_mntm_paths)

    backfilled = sorted(e.path for e, _ in ofw.included)
    expected = sorted(rules.ofw.expected_backfill or [])
    if rules.ofw.expected_backfill is not None and backfilled != expected:
        raise RuntimeError(
            "OFW backfill set drifted from configs/corpus_filter.yaml expected_backfill.\n"
            f"  unexpected: {sorted(set(backfilled) - set(expected))}\n"
            f"  missing:    {sorted(set(expected) - set(backfilled))}"
        )
    overlap = primary_paths & set(backfilled)
    if overlap:
        raise RuntimeError(f"OFW backfill overlaps Momentum paths: {sorted(overlap)[:5]}")

    records = build_records([mntm, ofw], pin.pin_version, ingested_at)
    apps, fam_errors = parse_app_manifests(mntm)

    def counter(key):
        return dict(sorted(Counter(getattr(r, key) for r in records).items()))

    summary = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "pin_version": pin.pin_version,
        "ingested_at": ingested_at,
        "repos": {
            s.pin.repo_key: {
                "git_commit": s.pin.git_commit,
                "head_matches_pin": s.head_matches_pin,
                "included_files": len(s.included),
                "decisions": dict(sorted(s.decisions.items())),
            }
            for s in (mntm, ofw)
        },
        "ofw_backfilled_docs": backfilled,
        "totals": {
            "records": len(records),
            "bytes": sum(r.size_bytes for r in records),
            "lines": sum(r.line_count for r in records),
        },
        "by_bucket": counter("bucket"),
        "by_source_type": counter("source_type"),
        "by_language": counter("language"),
        "by_license": counter("license"),
        "bytes_by_bucket": {
            b: sum(r.size_bytes for r in records if r.bucket == b) for b in sorted({r.bucket for r in records})
        },
        "non_utf8_files": [r.record_id for r in records if not r.utf8_valid],
        "license_needs_review": sorted({posixpath.dirname(r.source_path) for r in records if r.license == "NEEDS_REVIEW"}),
        "apps": {
            "manifest_files": sum(1 for r in records if r.source_type == "app_manifest"),
            "app_entries": len(apps),
            "parse_errors": fam_errors,
            "by_apptype": dict(sorted(Counter(a.apptype.name for a in apps).items())),
            "fap_buildable_entries": sum(1 for a in apps if a.is_fap),
        },
        "content_digest": content_digest(records),
    }
    return AuditResult(records, apps, fam_errors, summary)


def write_outputs(result: AuditResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "manifest.jsonl").open("w", encoding="utf-8") as fh:
        for r in result.records:
            fh.write(r.model_dump_json() + "\n")
    with (out_dir / "apps.jsonl").open("w", encoding="utf-8") as fh:
        for a in result.apps:
            fh.write(a.model_dump_json() + "\n")
    (out_dir / "manifest_summary.json").write_text(json.dumps(result.summary, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    args = ap.parse_args(argv)

    result = run_audit()
    write_outputs(result, args.out)
    s = result.summary
    print(f"records={s['totals']['records']} bytes={s['totals']['bytes']:,} lines={s['totals']['lines']:,}")
    print(f"by_bucket={s['by_bucket']}  by_license={s['by_license']}")
    print(
        f"apps: {s['apps']['manifest_files']} manifests, {s['apps']['app_entries']} App() entries, "
        f"{len(s['apps']['parse_errors'])} parse errors"
    )
    for key, info in s["repos"].items():
        if not info["head_matches_pin"]:
            print(f"WARNING: {key} working-tree HEAD != pinned commit (content still read from the pin)")
    print(f"content_digest={s['content_digest']}")
    print(f"wrote {args.out}")
    return 1 if result.fam_errors else 0


if __name__ == "__main__":
    sys.exit(main())
