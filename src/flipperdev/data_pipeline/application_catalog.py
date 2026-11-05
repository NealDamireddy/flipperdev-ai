"""Pinned app catalog discovery and bounded source intake; never a training exporter."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import urllib.request

import yaml

CATALOG_URL = "https://github.com/flipperdevices/flipper-application-catalog"
MAX_ARCHIVE = 20 * 1024 * 1024
MAX_FILE = 256 * 1024
MAX_SOURCE_TOTAL = 4 * 1024 * 1024
GATES = ["file_license_review", "pinned_sdk_build", "behavior_review",
         "family_and_holdout_overlap_review", "deduplication", "independent_admission_review"]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        raise ValueError("Invalid relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or ":" in value:
        raise ValueError("Unsafe relative path")
    return path.as_posix()


def parse_manifest(path: str, raw: bytes, revision: str) -> dict:
    parts = PurePosixPath(safe_path(path)).parts
    if len(parts) != 4 or parts[0] != "applications" or parts[3] != "manifest.yml":
        raise ValueError("Unexpected catalog manifest path")
    manifest = yaml.safe_load(raw)
    source = manifest["sourcecode"]
    if source["type"] != "git":
        raise ValueError("Unsupported source type")
    loc = source["location"]
    commit = str(loc["commit_sha"])
    if not re.fullmatch(r"[0-9a-fA-F]{40}", commit):
        raise ValueError("Source must pin a full Git commit")
    origin = loc["origin"]
    if not isinstance(origin, str) or not origin.startswith("https://"):
        raise ValueError("Source must use HTTPS")
    origin = origin.rstrip("/").removesuffix(".git")
    subdir_value = loc.get("subdir")
    subdir = safe_path("." if subdir_value is None else subdir_value)
    return {
        "app_id": parts[2], "category": parts[1],
        "catalog_repository": CATALOG_URL, "catalog_commit": revision,
        "manifest_path": path, "manifest_sha256": sha(raw),
        "repository": origin, "commit": commit.lower(), "subdir": subdir,
        # Same repository across commits/subdirs must be reviewed as one leakage group.
        "repository_group": origin.lower(),
        "source_key": sha(f"{origin.lower()}@{commit.lower()}:{subdir}".encode()),
        "status": "discovery_only", "training_eligible": False, "split": None,
        "license_status": "unverified", "required_gates": GATES,
    }


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def discover(repo: Path, revision: str, out: Path) -> list[dict]:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Catalog revision must be a full commit SHA")
    if git(repo, "rev-parse", f"{revision}^{{commit}}").decode().strip() != revision:
        raise ValueError("Catalog commit mismatch")
    out.mkdir(parents=True, exist_ok=False)
    rows, rejected = [], []
    paths = git(repo, "ls-tree", "-r", "--name-only", revision, "applications").decode().splitlines()
    for path in sorted(p for p in paths if p.endswith("/manifest.yml")):
        raw = git(repo, "show", f"{revision}:{path}")
        try:
            if len(raw) > MAX_FILE:
                raise ValueError("Manifest too large")
            row = parse_manifest(path, raw, revision)
        except (ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
            rejected.append({"path": path, "sha256": sha(raw), "reason": str(exc)})
            continue
        saved = out / "manifests" / path
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(raw)
        rows.append(row)
    payload = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode()
    (out / "sources.jsonl").write_bytes(payload)
    write_json(out / "rejected.json", rejected)
    write_json(out / "summary.json", {
        "catalog_repository": CATALOG_URL, "catalog_commit": revision,
        "sources_sha256": sha(payload), "apps": len(rows), "rejected": len(rejected),
        "repositories": len({r["repository_group"] for r in rows}),
        "categories": dict(Counter(r["category"] for r in rows)),
        "training_admissions": 0,
    })
    return rows


def select_archive(raw: bytes, subdir: str) -> dict[str, bytes]:
    """Read bounded text only, without extracting links or executing build hooks."""
    subdir = safe_path(subdir)
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for i, member in enumerate(archive):
            if i >= 20000:
                raise ValueError("Archive has too many entries")
            if not member.isfile():
                continue
            path = PurePosixPath(safe_path(member.name))
            if len(path.parts) < 2:
                continue
            rel = PurePosixPath(*path.parts[1:])
            base = rel.name.lower()
            license_file = base.startswith(("license", "copying", "notice"))
            in_app = subdir == "." or rel.is_relative_to(PurePosixPath(subdir))
            # Ancestor license files also matter for apps in monorepositories.
            ancestor_license = license_file and (rel.parent == PurePosixPath(".") or
                PurePosixPath(subdir).is_relative_to(rel.parent))
            if not (ancestor_license or (in_app and (license_file or rel.suffix.lower() in
                    {".c", ".h", ".fam", ".md", ".js"}))):
                continue
            if member.size > MAX_FILE:
                raise ValueError(f"Selected file exceeds byte limit: {rel}")
            total += member.size
            if total > MAX_SOURCE_TOTAL:
                raise ValueError("Selected source exceeds total byte limit")
            content = archive.extractfile(member).read()
            content.decode("utf-8")
            if b"\x00" in content or str(rel) in files:
                raise ValueError("Binary or duplicate source path")
            files[str(rel)] = content
    if not files:
        raise ValueError("Archive contains no selected source files")
    return files


def fetch_source(row: dict, out: Path) -> dict:
    match = re.fullmatch(r"https://github.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", row["repository"])
    if not match:
        raise ValueError("Automatic source fetch supports GitHub HTTPS repositories only")
    url = f"https://codeload.github.com/{match[1]}/{match[2]}/tar.gz/{row['commit']}"
    with urllib.request.urlopen(url, timeout=60) as response:
        raw = response.read(MAX_ARCHIVE + 1)
    if len(raw) > MAX_ARCHIVE:
        raise ValueError("Source archive exceeds byte limit")
    files = select_archive(raw, row["subdir"])
    target = out / "source_snapshots" / row["source_key"]
    target.mkdir(parents=True, exist_ok=False)
    records = []
    for name, content in sorted(files.items()):
        dest = target / "files" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        records.append({"path": name, "sha256": sha(content), "bytes": len(content)})
    receipt = {**row, "status": "quarantined_pending_verification",
               "archive_url": url, "archive_sha256": sha(raw), "files": records,
               "scope": "bounded text snapshot; dependencies and binaries not fetched",
               "license_evidence_paths": [r["path"] for r in records if
                   Path(r["path"]).name.lower().startswith(("license", "copying", "notice"))]}
    write_json(target / "receipt.json", receipt)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fetch-app", action="append", default=[], help="Optional app ID to snapshot")
    args = parser.parse_args()
    rows = discover(args.catalog, args.commit, args.out)
    receipts, errors = [], []
    for app in sorted(set(args.fetch_app)):
        matches = [r for r in rows if r["app_id"] == app]
        try:
            if len(matches) != 1:
                raise ValueError("App ID missing or ambiguous")
            receipts.append(fetch_source(matches[0], args.out))
        except Exception as exc:
            errors.append({"app_id": app, "error": str(exc)})
    write_json(args.out / "snapshot_results.json", {"snapshots": receipts, "errors": errors})
    print((args.out / "summary.json").read_text())
    if errors:
        raise SystemExit("Some snapshots failed; see snapshot_results.json")


if __name__ == "__main__":
    main()
