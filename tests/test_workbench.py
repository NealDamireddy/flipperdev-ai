"""Evidence freshness tests; no inference or external SDK downloads."""
import json
from pathlib import Path

import pytest

from flipperdev.harness import sandbox_tools
from flipperdev.harness.model_contract import NormalizedToolResult
from flipperdev.harness.sandbox_tools import ToolExecutionReceipt, PermissionStatus
from flipperdev.harness.workbench import BuildWorkbench, file_sha, source_snapshot
from flipperdev.harness.workbench_tools import WorkbenchToolExecutor


@pytest.fixture
def bench(tmp_path, monkeypatch):
    app = BuildWorkbench(tmp_path / 'app', db_path=tmp_path / 'index.sqlite', ufbt_state_dir=tmp_path / 'sdk')
    monkeypatch.setattr(app, 'readiness', lambda: {'ready': True})
    monkeypatch.setattr(WorkbenchToolExecutor, 'sdk_identity', lambda self: {'test_fixture': 'sdk'}, raising=False)

    def compile_fake(root, **kwargs):
        artifact = app.records / 'artifacts/test/dist/demo.fap'
        artifact.parent.mkdir(parents=True, exist_ok=True)
        artifact.write_bytes(b'controlled build fixture')
        return {'success': True, 'returncode': 0, 'diagnostics': [],
                'fap_artifacts': [{'rel_path': 'dist/demo.fap', 'path': str(artifact), 'sha256': file_sha(artifact)}]}

    monkeypatch.setattr(sandbox_tools, 'run_isolated_ufbt_build', compile_fake)
    original_execute = app.executor.execute_tool_call

    def execute(call):
        if call.tool_name != 'compile_with_ufbt':
            return original_execute(call)
        build = sandbox_tools.run_isolated_ufbt_build(app.root)
        build.update(sdk_identity={'test_fixture': 'sdk'}, sdk_identity_unchanged=True,
                     source_snapshot=source_snapshot(app.root))
        return ToolExecutionReceipt(call_id=call.call_id, tool_name=call.tool_name,
            schema_valid=True, permission_status=PermissionStatus.PERMITTED,
            tool_result=NormalizedToolResult(call_id=call.call_id, tool_name=call.tool_name,
                success=True, output_json={'build': build, 'resource_diagnostics_summary': {'passed_under_assumptions': True}}))

    monkeypatch.setattr(app.executor, 'execute_tool_call', execute)
    app.call('write_file', {'rel_path': 'main.c', 'content': 'int main(void) { return 0; }\n'})
    yield app
    app.close()


def test_build_is_separate_from_behavior_and_invalidated_by_edit(bench):
    assert not bench.status()['compiled_artifact_verified']
    bench.call('compile_with_ufbt', {})
    current = bench.status()
    assert current['compiled_artifact_verified']
    assert current['behavioral_verification'] == 'not_run'
    assert current['full_task_success'] == 'not_established'
    bench.call('write_file', {'rel_path': 'main.c', 'content': 'int main(void) { return 1; }\n'})
    assert not bench.status()['build_evidence_current']
    assert not bench.status()['compiled_artifact_verified']


def test_binary_tampering_invalidates_verified_artifact(bench):
    bench.call('compile_with_ufbt', {})
    (bench.records / 'artifacts/test/dist/demo.fap').write_bytes(b'different artifact')
    status = bench.status()
    assert status['build_evidence_current']
    assert not status['compiled_artifact_verified']


def test_hidden_input_and_asset_changes_invalidate_build(bench):
    bench.call('compile_with_ufbt', {})
    (bench.root / '.extra.h').write_text('#define EXTRA 1\n')
    assert not bench.status()['compiled_artifact_verified']
    bench.call('compile_with_ufbt', {})
    (bench.root / 'icon.png').write_bytes(b'asset fixture')
    assert not bench.status()['compiled_artifact_verified']


def test_build_directory_header_is_a_real_input(bench):
    (bench.root / 'build').mkdir()
    header = bench.root / 'build/config.h'
    header.write_text('#define VALUE 1\n')
    bench.call('compile_with_ufbt', {})
    assert bench.status()['compiled_artifact_verified']
    header.write_text('#define VALUE 2\n')
    assert not bench.status()['compiled_artifact_verified']


def test_changed_sdk_identity_invalidates_build(bench, monkeypatch):
    bench.call('compile_with_ufbt', {})
    monkeypatch.setattr(bench.executor, 'sdk_identity', lambda: {'test_fixture': 'different_sdk'})
    assert not bench.status()['compiled_artifact_verified']
    assert not bench.status()['build_environment_current']


def test_receipt_must_match_the_inputs_actually_copied(bench, monkeypatch):
    execute = bench.executor.execute_tool_call

    def mismatched_copy(call):
        receipt = execute(call)
        receipt.tool_result.output_json['build']['source_snapshot']['main.c'] = '0' * 64
        return receipt

    monkeypatch.setattr(bench.executor, 'execute_tool_call', mismatched_copy)
    entry = bench.call('compile_with_ufbt', {})
    assert entry['source_digest_before'] == entry['source_digest_after']
    assert not entry['source_matches_build_snapshot']
    assert not bench.status()['compiled_artifact_verified']


def test_last_failed_build_supersedes_previous_success(bench, monkeypatch):
    bench.call('compile_with_ufbt', {})
    monkeypatch.setattr(sandbox_tools, 'run_isolated_ufbt_build',
                        lambda *a, **kw: {'success': False, 'returncode': 2, 'fap_artifacts': []})
    bench.call('compile_with_ufbt', {})
    assert not bench.status()['compiled_artifact_verified']


def test_receipts_persist_across_sessions_outside_workspace(bench):
    bench.call('compile_with_ufbt', {})
    assert not bench.records.is_relative_to(bench.root)
    entries = [json.loads(line) for line in (bench.records / 'tool_receipts.jsonl').read_text().splitlines()]
    assert len(entries) == 2
    assert entries[-1]['receipt']['tool_name'] == 'compile_with_ufbt'
    reopened = BuildWorkbench(bench.root, db_path=bench.executor.db_path,
                              ufbt_state_dir=bench.executor.ufbt_state_dir)
    try:
        assert reopened.status()['compiled_artifact_verified']
        assert reopened.handoff()['frontier_model_required'] is False
    finally:
        reopened.close()


def test_source_snapshot_rejects_symlinks(tmp_path):
    root = tmp_path / 'app'
    root.mkdir()
    (root / 'escape.c').symlink_to(tmp_path / 'other.c')
    with pytest.raises(ValueError, match='Symlinks'):
        source_snapshot(root)


def test_evidence_symlink_is_rejected(bench, tmp_path):
    (bench.records / 'last_build.json').symlink_to(tmp_path / 'outside.json')
    with pytest.raises(ValueError, match='symlinks'):
        bench.status()
