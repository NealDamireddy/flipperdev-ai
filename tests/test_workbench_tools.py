"""Offline tests for workbench schema, sandbox, precondition and receipt contracts."""
import ast
import hashlib
import json
from pathlib import Path

import pytest

from flipperdev.config import load_firmware_pin
from flipperdev.harness.model_contract import NormalizedToolCall
from flipperdev.harness.sandbox_tools import HarnessToolExecutor, PermissionStatus
from flipperdev.harness.workbench_tools import WorkbenchToolExecutor


def sha(value: str | bytes) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def call(executor, tool_name, **arguments):
    return executor.execute_tool_call(NormalizedToolCall(call_id="test-call", tool_name=tool_name, arguments=arguments))


@pytest.fixture
def bench(tmp_path):
    pin = load_firmware_pin()
    state = tmp_path / "sdk"
    sdk_root = state / "current/sdk_headers/f7_sdk"
    (sdk_root / "lib/toolbox").mkdir(parents=True)
    (sdk_root / "lib/toolbox/sample.h").write_text("#pragma once\n/** Sample */\nint sample(void);\n")
    (state / "current/ufbt_state.json").write_text(json.dumps({
        "git_commit": pin.momentum.git_commit,
        "sdk_sha256": pin.momentum.sdk.sha256,
        "hw_target": pin.momentum.sdk.hw_target,
    }))
    executor = WorkbenchToolExecutor(tmp_path / "workspace", ufbt_state_dir=state, enable_rag=False, use_dense_rag=False)
    yield executor, sdk_root
    executor.close()


def test_inherited_tools_and_rag_switch_are_preserved(bench):
    executor, _ = bench
    for rag in (False, True):
        inherited = HarnessToolExecutor.get_tool_specs(enable_rag=rag)
        actual = WorkbenchToolExecutor.get_tool_specs(enable_rag=rag)
        inherited_by_name = {s.name: s for s in inherited}
        actual_by_name = {s.name: s for s in actual}
        assert all(actual_by_name[name] == spec for name, spec in inherited_by_name.items() if name != "compile_with_ufbt")
        assert actual_by_name["compile_with_ufbt"].parameters_json_schema == inherited_by_name["compile_with_ufbt"].parameters_json_schema
        assert set(actual_by_name) - set(inherited_by_name) == {"scaffold_application", "read_sdk_header", "patch_file"}
        assert all(s.parameters_json_schema["additionalProperties"] is False for s in actual)
    written = call(executor, "write_file", rel_path="notes.txt", content="existing")
    assert written.tool_result.success and written.side_effects_occurred
    assert call(executor, "read_file", rel_path="notes.txt").tool_result.output_json["content"] == "existing"
    assert call(executor, "search_firmware_docs", query="timer").permission_status == PermissionStatus.BLOCKED_UNKNOWN_TOOL


def test_scaffold_generates_valid_escaped_manifest_and_receipts(bench):
    executor, _ = bench
    name = 'Name "quoted" \\ end'
    receipt = call(executor, "scaffold_application", app_id="demo_app", name=name)
    assert receipt.tool_result.success and receipt.schema_valid
    assert receipt.permission_status == PermissionStatus.PERMITTED
    assert receipt.side_effects_occurred and len(receipt.file_mutations) == 2
    assert receipt.tool_result.output_json["entry_point"] == "demo_app_app"
    source = executor.sandbox.read_file("main.c")["content"]
    assert "int32_t demo_app_app(void* context)" in source and "UNUSED(context)" in source
    manifest = executor.sandbox.read_file("application.fam")["content"]
    tree = ast.parse(manifest)
    kwargs = {kw.arg: kw.value for kw in tree.body[0].value.keywords}
    assert ast.literal_eval(kwargs["name"]) == name
    for mutation in receipt.file_mutations:
        assert not mutation.existed_before and mutation.before_sha256 is None
        assert mutation.after_sha256 == executor.sandbox.read_file(mutation.rel_path)["sha256"]
    assert receipt.model_dump(mode="json")["tool_result"]["success"] is True


@pytest.mark.parametrize("existing", ["main.c", "application.fam"])
def test_scaffold_preflights_all_targets_without_overwrite(bench, existing):
    executor, _ = bench
    executor.sandbox.write_file(existing, "keep me")
    receipt = call(executor, "scaffold_application", app_id="demo", name="Demo")
    assert not receipt.tool_result.success
    assert receipt.tool_result.output_json["error"] == "SCAFFOLD_TARGET_EXISTS"
    assert not receipt.side_effects_occurred and receipt.file_mutations == []
    assert executor.sandbox.read_file(existing)["content"] == "keep me"
    assert set(p.name for p in executor.sandbox.workspace_root.iterdir()) == {existing}


@pytest.mark.parametrize("arguments", [
    {"app_id": "x); evil()", "name": "Valid"},
    {"app_id": "x" * 49, "name": "Valid"},
    {"app_id": "demo", "name": "bad\nname"},
    {"app_id": "demo", "name": "  "},
    {"app_id": "demo", "name": "n" * 65},
    {"app_id": "demo", "name": "Valid", "template": "unknown"},
    {"app_id": "demo", "name": "Valid", "overwrite": True},
])
def test_scaffold_rejects_invalid_schema_before_mutation(bench, arguments):
    executor, _ = bench
    receipt = call(executor, "scaffold_application", **arguments)
    assert receipt.permission_status == PermissionStatus.BLOCKED_INVALID_SCHEMA
    assert not receipt.schema_valid and not receipt.side_effects_occurred
    assert not list(executor.sandbox.workspace_root.iterdir())


def test_malformed_tool_json_uses_existing_receipt_contract(bench):
    executor, _ = bench
    receipt = executor.execute_tool_call(NormalizedToolCall(
        call_id="bad-json", tool_name="patch_file", arguments={}, parse_error="Malformed JSON", raw_arguments_text="{",
    ))
    assert not receipt.schema_valid
    assert receipt.permission_status == PermissionStatus.BLOCKED_INVALID_SCHEMA
    assert receipt.tool_result.output_json["error"] == "INVALID_TOOL_CALL_JSON"
    assert not receipt.side_effects_occurred


def test_patch_exact_hash_guard_and_empty_replacement(bench):
    executor, _ = bench
    before = "int value = 1;\n// remove me\n"
    executor.sandbox.write_file("main.c", before)
    receipt = call(executor, "patch_file", rel_path="main.c", expected_sha256=sha(before), old_text="// remove me\n", new_text="")
    after = "int value = 1;\n"
    assert receipt.tool_result.success and receipt.side_effects_occurred
    assert executor.sandbox.read_file("main.c")["content"] == after
    assert len(receipt.file_mutations) == 1
    assert receipt.file_mutations[0].before_sha256 == sha(before)
    assert receipt.file_mutations[0].after_sha256 == sha(after)
    stale = call(executor, "patch_file", rel_path="main.c", expected_sha256=sha(before), old_text="1", new_text="2")
    assert stale.tool_result.output_json["error"] == "STALE_FILE"
    assert not stale.side_effects_occurred
    assert executor.sandbox.read_file("main.c")["content"] == after


@pytest.mark.parametrize("text,old,new,error", [
    ("aaa", "aa", "b", "PATCH_TEXT_NOT_UNIQUE"),
    ("foo foo", "foo", "bar", "PATCH_TEXT_NOT_UNIQUE"),
    ("one", "missing", "two", "PATCH_TEXT_NOT_FOUND"),
    ("one", "one", "one", "EMPTY_PATCH"),
    ("one", "", "two", "SCHEMA_VALIDATION_ERROR"),
])
def test_patch_failures_leave_file_unchanged(bench, text, old, new, error):
    executor, _ = bench
    executor.sandbox.write_file("main.c", text)
    receipt = call(executor, "patch_file", rel_path="main.c", expected_sha256=sha(text), old_text=old, new_text=new)
    assert not receipt.tool_result.success and receipt.tool_result.output_json["error"] == error
    assert not receipt.side_effects_occurred and not receipt.file_mutations
    assert executor.sandbox.read_file("main.c")["content"] == text


def test_patch_rejects_non_utf8_and_size_limit(bench):
    executor, _ = bench
    target = executor.sandbox.workspace_root / "main.c"
    target.write_bytes(b"x\xff")
    invalid = call(executor, "patch_file", rel_path="main.c", expected_sha256=sha(b"x\xff"), old_text="x", new_text="y")
    assert invalid.tool_result.output_json["error"] == "INVALID_UTF8"
    assert target.read_bytes() == b"x\xff"
    executor.sandbox.max_file_bytes = 4
    target.write_text("x")
    oversized = call(executor, "patch_file", rel_path="main.c", expected_sha256=sha("x"), old_text="x", new_text="12345")
    assert oversized.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION
    assert not oversized.side_effects_occurred and target.read_text() == "x"


def test_workspace_symlink_and_traversal_block_mutations(bench, tmp_path):
    executor, _ = bench
    outside = tmp_path / "outside.c"
    outside.write_text("original")
    (executor.sandbox.workspace_root / "main.c").symlink_to(outside)
    for receipt in [
        call(executor, "patch_file", rel_path="main.c", expected_sha256=sha("original"), old_text="original", new_text="changed"),
        call(executor, "patch_file", rel_path="../outside.c", expected_sha256=sha("original"), old_text="original", new_text="changed"),
        call(executor, "scaffold_application", app_id="demo", name="Demo"),
    ]:
        assert receipt.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION
        assert not receipt.side_effects_occurred
    assert outside.read_text() == "original"
    assert not (executor.sandbox.workspace_root / "application.fam").exists()


def test_sdk_read_returns_exact_range_hash_and_revision(bench):
    executor, sdk_root = bench
    receipt = call(executor, "read_sdk_header", include_path="lib/toolbox/sample.h", start_line=2, max_lines=1)
    assert receipt.tool_result.success and not receipt.side_effects_occurred
    out = receipt.tool_result.output_json
    assert out["content"] == "/** Sample */\n"
    assert out["sha256"] == sha((sdk_root / "lib/toolbox/sample.h").read_bytes())
    assert out["slice_sha256"] == sha(out["content"])
    assert (out["start_line"], out["end_line"], out["total_lines"]) == (2, 2, 3)
    assert out["has_more_lines"]
    assert out["resolved_sdk_relative_path"] == "lib/toolbox/sample.h"
    assert receipt.retrieved_revisions == ["momentum@" + load_firmware_pin().momentum.git_commit]
    assert not call(executor, "read_sdk_header", include_path="toolbox/sample.h").tool_result.success


@pytest.mark.parametrize("path", ["../private.h", "/tmp/private.h", "lib/../../private.h", "lib\\private.h", "lib/toolbox/sample.c"])
def test_sdk_read_rejects_escape_and_non_headers(bench, path):
    executor, _ = bench
    receipt = call(executor, "read_sdk_header", include_path=path)
    assert receipt.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION
    assert not receipt.side_effects_occurred


def test_sdk_read_rejects_symlink_file_directory_and_root(bench, tmp_path):
    executor, sdk_root = bench
    outside = tmp_path / "private.h"
    outside.write_text("private")
    (sdk_root / "link.h").symlink_to(outside)
    (sdk_root / "linked").symlink_to(tmp_path, target_is_directory=True)
    for path in ("link.h", "linked/private.h"):
        receipt = call(executor, "read_sdk_header", include_path=path)
        assert receipt.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION
    sdk_root.rename(sdk_root.with_name("real_sdk"))
    sdk_root.symlink_to(sdk_root.with_name("real_sdk"), target_is_directory=True)
    receipt = call(executor, "read_sdk_header", include_path="lib/toolbox/sample.h")
    assert receipt.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION


def test_sdk_read_pin_and_range_failures_are_structured(bench):
    executor, _ = bench
    out_of_range = call(executor, "read_sdk_header", include_path="lib/toolbox/sample.h", start_line=9)
    assert out_of_range.tool_result.output_json["error"] == "LINE_RANGE_OUT_OF_BOUNDS"
    for bounds in ({"max_lines": 401}, {"start_line": 0}, {"max_lines": True}):
        receipt = call(executor, "read_sdk_header", include_path="lib/toolbox/sample.h", **bounds)
        assert receipt.permission_status == PermissionStatus.BLOCKED_INVALID_SCHEMA
    state = executor.ufbt_state_dir / "current/ufbt_state.json"
    metadata = json.loads(state.read_text())
    metadata["git_commit"] = "0" * 40
    state.write_text(json.dumps(metadata))
    mismatched = call(executor, "read_sdk_header", include_path="lib/toolbox/sample.h")
    assert mismatched.tool_result.output_json["error"] == "SDK_PIN_MISMATCH"
    assert not mismatched.side_effects_occurred


def test_partial_scaffold_io_failure_reports_completed_mutation(bench, monkeypatch):
    executor, _ = bench
    real_write = executor.sandbox.write_file
    def fail_second(rel_path, *args, **kwargs):
        if rel_path == "main.c":
            raise OSError("simulated filesystem failure")
        return real_write(rel_path, *args, **kwargs)
    monkeypatch.setattr(executor.sandbox, "write_file", fail_second)
    receipt = call(executor, "scaffold_application", app_id="demo", name="Demo")
    assert not receipt.tool_result.success
    assert receipt.tool_result.output_json["error"] == "LOCAL_FILE_ERROR"
    assert receipt.side_effects_occurred
    assert [m.rel_path for m in receipt.file_mutations] == ["application.fam"]


@pytest.fixture
def build_bench(bench, monkeypatch):
    import flipperdev.harness.workbench_tools as module
    executor, sdk_root = bench
    state = executor.ufbt_state_dir
    (state / "current/sdk_headers/sdk.opts").write_text('{"cc_args":"-DFURI_NDEBUG"}\n')
    scripts = state / "current/scripts/ufbt"
    scripts.mkdir(parents=True)
    (scripts / "SConstruct").write_text("# Trusted SDK build fixture\n")
    compiler = state / "toolchain/current/bin/arm-none-eabi-gcc"
    compiler.parent.mkdir(parents=True)
    compiler.write_text("#!/bin/sh\nexit 0\n")
    compiler.chmod(0o755)
    ufbt = state / "ufbt-test"
    ufbt.write_text("#!/bin/sh\nexit 0\n")
    ufbt.chmod(0o755)
    monkeypatch.setattr(module, "ufbt_executable", lambda: ufbt)
    assert call(executor, "scaffold_application", app_id="demo", name="Demo").tool_result.success
    return executor, sdk_root, module


def fake_build_success(root, **kwargs):
    artifact = root / "dist/demo.fap"
    artifact.parent.mkdir()
    artifact.write_bytes(b"fresh fake compiled artifact")
    return {"success": True, "returncode": 0, "timed_out": False,
            "isolation_mode": "test_fake_build_no_compiler_execution", "diagnostics": [],
            "fap_artifacts": [{"rel_path": "dist/demo.fap", "size_bytes": artifact.stat().st_size,
                               "sha256": sha(artifact.read_bytes())}]}


def test_compile_uses_temporary_copy_preserves_dist_and_hidden_build_inputs(build_bench, monkeypatch):
    executor, _, module = build_bench
    root = executor.sandbox.workspace_root
    (root / "dist").mkdir()
    (root / "dist/important.txt").write_text("keep original dist")
    (root / "build").mkdir()
    (root / "build/user_header.h").write_text("#define USER_VALUE 1\n")
    (root / ".hidden").mkdir()
    (root / ".hidden/hidden.h").write_text("#define HIDDEN_VALUE 2\n")
    (root / ".vscode").mkdir()
    (root / ".vscode/settings.json").write_text("{}\n")
    (root / ".git").mkdir()
    (root / ".git/config").write_text("git config is excluded")
    before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    copied_roots = []
    def verify_copy(build_root, **kwargs):
        copied_roots.append(build_root)
        assert build_root != root
        assert not (build_root / "dist").exists()
        assert not (build_root / ".git").exists()
        assert (build_root / "build/user_header.h").read_text() == "#define USER_VALUE 1\n"
        assert (build_root / ".hidden/hidden.h").read_text() == "#define HIDDEN_VALUE 2\n"
        assert (build_root / ".vscode/settings.json").read_text() == "{}\n"
        (build_root / "main.c").write_text("// build modifies only its temporary copy\n")
        return fake_build_success(build_root, **kwargs)
    monkeypatch.setattr(module, "run_isolated_ufbt_build", verify_copy)
    receipt = call(executor, "compile_with_ufbt", clean=True)
    assert receipt.tool_result.success and receipt.side_effects_occurred
    build = receipt.tool_result.output_json["build"]
    assert build["success"] and build["sdk_identity_unchanged"]
    assert build["sdk_identity"] == executor.sdk_identity()
    assert "build/user_header.h" in build["source_snapshot"]
    assert ".hidden/hidden.h" in build["source_snapshot"]
    assert ".vscode/settings.json" in build["source_snapshot"]
    assert not any(k.startswith(("dist/", ".git/")) for k in build["source_snapshot"])
    artifact = build["fap_artifacts"][0]
    published = Path(artifact["path"])
    assert published == root.parent / ("." + root.name + ".flipperdev") / "artifacts/test-call/dist/demo.fap"
    assert artifact["absolute_path"] == str(published)
    assert artifact["rel_path"] == "dist/demo.fap" and sha(published.read_bytes()) == artifact["sha256"]
    assert before == {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert not copied_roots[0].exists()


@pytest.mark.parametrize("bad_manifest", [
    "__import__('pathlib').Path('EXECUTED').write_text('bad')\nApp(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app')",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', name=__import__('os').getcwd())",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', fap_extbuild=[ExtFile(path='x',command='touch BAD')])",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', fap_private_libs=[])",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', cflags=['-include /private/header.h'])",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', sources=['../private.c'])",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', sources=['.'])",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', fap_icon='$HOME/secret.png')",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', fap_icon='/private/secret.png')",
    "App(appid='demo', apptype=FlipperAppType.PLUGIN, entry_point='demo_app')",
    "App(appid='demo', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app', stack_size=4*1024)",
    "App(appid='one', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app')\nApp(appid='two', apptype=FlipperAppType.EXTERNAL, entry_point='demo_app')",
])
def test_executable_or_unsafe_manifest_rejected_before_build(build_bench, monkeypatch, bad_manifest):
    executor, _, module = build_bench
    target = executor.sandbox.workspace_root / "application.fam"
    target.write_text(bad_manifest)
    def forbidden(*args, **kwargs):
        pytest.fail("Unsafe manifest reached build execution")
    monkeypatch.setattr(module, "run_isolated_ufbt_build", forbidden)
    receipt = call(executor, "compile_with_ufbt")
    assert not receipt.tool_result.success
    assert receipt.tool_result.output_json["error"] == "UNSAFE_MANIFEST"
    assert not receipt.side_effects_occurred
    assert target.read_text() == bad_manifest
    assert not (executor.sandbox.workspace_root / "EXECUTED").exists()


@pytest.mark.parametrize("hook", ["SConstruct", "sub/SConscript", ".hidden/init.py", "build/init.pyc", "sub/application.fam", ".sconsign.dblite"])
def test_secondary_manifests_and_build_hooks_rejected(build_bench, monkeypatch, hook):
    executor, _, module = build_bench
    target = executor.sandbox.workspace_root / hook
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("untrusted executable input")
    monkeypatch.setattr(module, "run_isolated_ufbt_build", lambda *a, **k: pytest.fail("Hook reached build"))
    receipt = call(executor, "compile_with_ufbt")
    assert receipt.tool_result.output_json["error"] == "UNSAFE_BUILD_INPUT"
    assert not receipt.side_effects_occurred


def test_valid_literal_manifest_with_assets_and_sources(build_bench, monkeypatch):
    executor, _, module = build_bench
    root = executor.sandbox.workspace_root
    manifest = """# Ordinary manifest comments are allowed.
App(appid='demo', name='Demo', apptype=FlipperAppType.EXTERNAL,
    entry_point='demo_app', stack_size=4096, fap_version=(1, 2),
    sources=['*.c', 'build/*.c'], fap_icon='assets/icon.png',
    fap_icon_assets='assets', fap_icon_assets_symbol='demo_icons',
    fap_file_assets='data', fap_category='Tools', fap_description='A demo',
    fap_author='Author', fap_weburl='https://example.com')
"""
    (root / "application.fam").write_text(manifest)
    (root / "assets").mkdir()
    (root / "assets/icon.png").write_bytes(b"asset bytes copied without execution")
    (root / "data").mkdir()
    monkeypatch.setattr(module, "run_isolated_ufbt_build", fake_build_success)
    receipt = call(executor, "compile_with_ufbt")
    assert receipt.tool_result.success
    assert receipt.tool_result.output_json["build"]["success"]
    assert receipt.tool_result.output_json["build"]["validated_manifest"]["fap_version"] == (1, 2)


def test_invalid_sdk_pin_or_missing_compiler_blocks_build(build_bench, monkeypatch):
    executor, _, module = build_bench
    monkeypatch.setattr(module, "run_isolated_ufbt_build", lambda *a, **k: pytest.fail("Unready SDK reached build"))
    state = executor.ufbt_state_dir / "current/ufbt_state.json"
    old = state.read_text()
    meta = json.loads(old)
    meta["sdk_sha256"] = "0" * 64
    state.write_text(json.dumps(meta))
    receipt = call(executor, "compile_with_ufbt")
    assert receipt.tool_result.output_json["error"] == "SDK_PIN_MISMATCH"
    assert not receipt.side_effects_occurred
    state.write_text(old)
    (executor.ufbt_state_dir / "toolchain/current/bin/arm-none-eabi-gcc").unlink()
    receipt = call(executor, "compile_with_ufbt")
    assert receipt.tool_result.output_json["error"] == "COMPILER_NOT_READY"
    assert not receipt.side_effects_occurred


def test_sdk_header_change_during_build_invalidates_success(build_bench, monkeypatch):
    executor, sdk_root, module = build_bench
    def changing_sdk(root, **kwargs):
        result = fake_build_success(root, **kwargs)
        (sdk_root / "lib/toolbox/sample.h").write_text("// Changed SDK header\n")
        return result
    monkeypatch.setattr(module, "run_isolated_ufbt_build", changing_sdk)
    receipt = call(executor, "compile_with_ufbt")
    build = receipt.tool_result.output_json["build"]
    assert not build["sdk_identity_unchanged"] and not build["success"]
    assert build["sdk_identity"]["sdk_header_tree_sha256"] != build["sdk_identity_after"]["sdk_header_tree_sha256"]
    assert build["fap_artifacts"] == []


def test_build_publication_never_overwrites_prior_call(build_bench, monkeypatch):
    executor, _, module = build_bench
    monkeypatch.setattr(module, "run_isolated_ufbt_build", fake_build_success)
    first = call(executor, "compile_with_ufbt")
    artifact = Path(first.tool_result.output_json["build"]["fap_artifacts"][0]["path"])
    before = artifact.read_bytes()
    monkeypatch.setattr(module, "run_isolated_ufbt_build", lambda *a, **k: pytest.fail("Existing call artifact should reject before building"))
    again = call(executor, "compile_with_ufbt")
    assert again.tool_result.output_json["error"] == "ARTIFACT_PATH_EXISTS"
    assert artifact.read_bytes() == before
    assert not again.side_effects_occurred


def test_build_rejects_input_and_artifact_directory_symlinks(build_bench, monkeypatch, tmp_path):
    executor, _, module = build_bench
    root = executor.sandbox.workspace_root
    monkeypatch.setattr(module, "run_isolated_ufbt_build", lambda *a, **k: pytest.fail("Symlink should block build"))
    (root / "linked.h").symlink_to(tmp_path / "private.h")
    receipt = call(executor, "compile_with_ufbt")
    assert receipt.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION
    (root / "linked.h").unlink()
    records = root.parent / ("." + root.name + ".flipperdev")
    records.mkdir()
    (records / "artifacts").symlink_to(tmp_path, target_is_directory=True)
    receipt = call(executor, "compile_with_ufbt")
    assert receipt.permission_status == PermissionStatus.BLOCKED_SANDBOX_VIOLATION
    assert not receipt.side_effects_occurred


def test_preexisting_fap_input_does_not_count_as_fresh_output(build_bench, monkeypatch):
    executor, _, module = build_bench
    (executor.sandbox.workspace_root / "previous.fap").write_bytes(b"old artifact")
    def stale_only(root, **kwargs):
        assert (root / "previous.fap").read_bytes() == b"old artifact"
        return {"success": True, "returncode": 0, "fap_artifacts": [
            {"rel_path": "previous.fap", "sha256": sha(b"old artifact"), "size_bytes": 12}]}
    monkeypatch.setattr(module, "run_isolated_ufbt_build", stale_only)
    receipt = call(executor, "compile_with_ufbt")
    build = receipt.tool_result.output_json["build"]
    assert not build["success"] and build["fap_artifacts"] == []
    assert (executor.sandbox.workspace_root / "previous.fap").read_bytes() == b"old artifact"
