import hashlib
import json
import os
import platform

import pytest

from flipper_hardware.build import build_app


pytestmark = pytest.mark.skipif(os.name != "posix", reason="isolated build requires POSIX process groups")


def _setup(tmp_path, body):
    source = tmp_path / "source"
    source.mkdir()
    (source / "application.fam").write_text('App(appid="example")')
    (source / "counter.c").write_text("int counter;")
    (source / "dist").mkdir()
    (source / "dist" / "stale.fap").write_bytes(b"\x7fELF" + bytes(80))
    sdk = tmp_path / "sdk"
    scripts = sdk / "current" / "scripts" / "ufbt"
    scripts.mkdir(parents=True)
    (scripts / "SConstruct").touch()
    for name in ("ufbt_state.json", "components.json"):
        (sdk / "current" / name).write_text("{}")
    toolchain = sdk / "toolchain" / f"{platform.machine()}-{platform.system().lower()}" / "bin"
    toolchain.mkdir(parents=True)
    for name in ("python3", "arm-none-eabi-gcc"):
        path = toolchain / name
        path.touch(mode=0o755)
    ufbt = tmp_path / "fake uFBT"
    ufbt.write_text("#!/bin/sh\n" + body)
    ufbt.chmod(0o755)
    return source, ufbt, sdk


def test_clean_build_records_snapshot_and_artifact(tmp_path):
    source, ufbt, sdk = _setup(tmp_path, """
test "$FBT_NOENV" = 1 || exit 9
test -e "$UFBT_HOME/current/ufbt_state.json" || exit 8
test ! -e dist/stale.fap || exit 7
mkdir dist
printf '\\177ELF' > dist/example.fap
dd if=/dev/zero bs=100 count=1 >> dist/example.fap
""")
    evidence = tmp_path / "evidence"
    report = build_app(source, ufbt, sdk, evidence)
    assert (report["status"], report["verification"]) == ("BUILT", "not_run")
    artifact = evidence / report["fap"]["path"]
    assert report["fap"]["sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest = json.loads((evidence / "sources.json").read_text())
    assert [entry["path"] for entry in manifest] == ["application.fam", "counter.c"]
    assert (source / "dist" / "stale.fap").exists()


@pytest.mark.parametrize(
    "body,code,timeout",
    [("exit 0", "build_artifact_missing", 5), ("sleep 10", "build_timeout", 0.2)],
)
def test_build_fails_without_a_fresh_artifact(tmp_path, body, code, timeout):
    source, ufbt, sdk = _setup(tmp_path, body)
    report = build_app(source, ufbt, sdk, tmp_path / "evidence", timeout=timeout)
    assert report["status"] == "ERROR"
    assert report["error"]["code"] == code
    assert "fap" not in report


def test_missing_sdk_is_rejected_before_spawn(tmp_path):
    source, ufbt, _ = _setup(tmp_path, "echo should not run")
    report = build_app(source, ufbt, tmp_path / "missing", tmp_path / "evidence")
    assert report["status"] == "ERROR"
    assert "log" not in report
