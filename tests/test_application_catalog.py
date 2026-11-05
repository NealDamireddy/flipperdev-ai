import io
import json
from pathlib import Path
import subprocess
import tarfile

import pytest

from flipperdev.data_pipeline.application_catalog import discover, parse_manifest, select_archive

REV = "a" * 40
MANIFEST = b"""sourcecode:
  type: git
  location:
    origin: https://github.com/example/apps.git
    commit_sha: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    subdir: apps/clock
"""


def test_manifest_keeps_pin_and_quarantine():
    row = parse_manifest("applications/Tools/clock/manifest.yml", MANIFEST, REV)
    assert row["repository"] == "https://github.com/example/apps"
    assert row["commit"] == REV
    assert row["subdir"] == "apps/clock"
    assert row["training_eligible"] is False
    assert row["split"] is None
    changed = parse_manifest("applications/Tools/clock/manifest.yml", MANIFEST.replace(b"a" * 40, b"b" * 40), REV)
    assert changed["repository_group"] == row["repository_group"]
    assert changed["source_key"] != row["source_key"]


@pytest.mark.parametrize("replacement", [b"main", b"../../escape", b"1234"])
def test_unpinned_source_rejected(replacement):
    with pytest.raises(ValueError):
        parse_manifest("applications/Tools/clock/manifest.yml", MANIFEST.replace(b"a" * 40, replacement), REV)


def make_archive(entries):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for path, content, kind in entries:
            info = tarfile.TarInfo(path)
            info.type = kind
            info.size = len(content) if kind == tarfile.REGTYPE else 0
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def test_subdir_licenses_and_links():
    raw = make_archive([
        ("repo/LICENSE", b"license", tarfile.REGTYPE),
        ("repo/apps/LICENSE", b"nested license", tarfile.REGTYPE),
        ("repo/apps/clock/main.c", b"int main() {}", tarfile.REGTYPE),
        ("repo/apps/other/main.c", b"excluded", tarfile.REGTYPE),
        ("repo/apps/clock/link.c", b"", tarfile.SYMTYPE),
        ("repo/apps/clock/image.png", b"binary", tarfile.REGTYPE),
    ])
    assert set(select_archive(raw, "apps/clock")) == {"LICENSE", "apps/LICENSE", "apps/clock/main.c"}


@pytest.mark.parametrize("path,content", [("repo/../escape.c", b"x"), ("repo/x.c", b"\x00"), ("repo/x.c", b"a" * 262145)])
def test_unsafe_archive_rejected(path, content):
    with pytest.raises(ValueError):
        select_archive(make_archive([(path, content, tarfile.REGTYPE)]), ".")


def test_discovery_uses_git_objects_and_replays_identically(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args]).decode().strip()
    git("init", "-q")
    path = repo / "applications/Tools/clock/manifest.yml"
    path.parent.mkdir(parents=True)
    path.write_bytes(MANIFEST)
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "fixture")
    revision = git("rev-parse", "HEAD")
    path.write_bytes(b"dirty working tree must not be consumed")
    for name in ("first", "second"):
        discover(repo, revision, tmp_path / name)
    for filename in ("sources.jsonl", "summary.json", "rejected.json"):
        assert (tmp_path / "first" / filename).read_bytes() == (tmp_path / "second" / filename).read_bytes()
    summary = json.loads((tmp_path / "first/summary.json").read_text())
    assert summary["apps"] == 1
    assert summary["training_admissions"] == 0
    with pytest.raises(FileExistsError):
        discover(repo, revision, tmp_path / "first")


def test_null_subdir_means_repository_root():
    row = parse_manifest("applications/Tools/clock/manifest.yml", MANIFEST.replace(b"subdir: apps/clock", b"subdir: null"), REV)
    assert row["subdir"] == "."
