"""Offline regressions for the controller's compiler-input contract."""
import hashlib
import json
from pathlib import Path

import pytest

from flipperdev.harness.agent_loop import (
    CodingTaskSpec, compute_workspace_digest, evaluate_workspace_verification,
)
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.model_contract import NormalizedToolCall


@pytest.fixture
def controller(tmp_path, monkeypatch):
    executor = ControllerWorkflowExecutor(
        tmp_path / 'app', behavior_suite=None, evidence_dir=tmp_path / 'evidence',
        enable_rag=False, use_dense_rag=False,
    )
    monkeypatch.setattr(executor, 'sdk_identity', lambda: {'sdk': 'offline-fixture'})
    builds = []

    def compile_fixture(root, **kwargs):
        builds.append({str(p.relative_to(root)): p.read_bytes()
                       for p in root.rglob('*') if p.is_file()})
        artifact = root / 'dist/demo.fap'
        artifact.parent.mkdir()
        artifact.write_bytes(b'offline compiler fixture')
        return {'success': True, 'returncode': 0, 'diagnostics': [],
                'fap_artifacts': [{'rel_path': 'dist/demo.fap',
                                   'sha256': hashlib.sha256(artifact.read_bytes()).hexdigest()}]}

    monkeypatch.setattr('flipperdev.harness.workbench_tools.run_isolated_ufbt_build', compile_fixture)
    task = CodingTaskSpec(task_id='inputs', title='Inputs', task_kind='repair',
                          user_prompt='Use the supplied header.', sdk_headers=[])
    executor.prepare_context(task)
    yield executor, task, builds
    executor.close()


@pytest.mark.parametrize('header', ['build/config.h', '.private/config.h', '.config.h'])
@pytest.mark.parametrize('require_behavior', [False, True])
def test_editing_copied_header_rebuilds_and_remains_in_context(controller, header, require_behavior, monkeypatch):
    ex, task, builds = controller
    task = task.model_copy(update={'require_behavior': require_behavior})
    monkeypatch.setattr(ex, 'verify_behavior', lambda: {'passed': True})
    ex.sandbox.write_file('main.c', '#include "' + header + '"\nint inputs_app(void* p){return VALUE;}')
    ex.sandbox.write_file(header, '#define VALUE 1\n')
    assert ex.controller_verify(task, 1).verified_pass
    assert len(builds) == 1
    old = ex.sandbox.read_file(header)
    receipt = ex.execute_tool_call(NormalizedToolCall(
        call_id='edit', tool_name='write_source',
        arguments={'rel_path': header, 'expected_sha256': old['sha256'], 'content': '#define VALUE 2\n'},
    ))
    assert receipt.tool_result.success
    state = json.loads(ex.model_messages([])[-1].content.split('\n', 1)[1])
    assert next(f for f in state['current_files'] if f['rel_path'] == header)['content'] == '#define VALUE 2\n'
    assert ex.controller_verify(task, 2).verified_pass
    assert len(builds) == 2
    assert builds[-1][header] == b'#define VALUE 2\n'
    assert ex.last_build_result['source_snapshot'] == ex.snapshot_source_hashes()


@pytest.mark.parametrize('change', ['header', 'asset', 'sdk'])
def test_static_acceptance_rejects_stale_copied_inputs_and_sdk(controller, change, monkeypatch):
    ex, task, builds = controller
    ex.sandbox.write_file('build/config.h', '#define VALUE 1\n')
    asset = ex.sandbox.workspace_root / 'asset.bin'
    asset.write_bytes(b'first')
    assert ex.controller_verify(task, 1).verified_pass
    if change == 'header':
        ex.sandbox.write_file('build/config.h', '#define VALUE 2\n')
    elif change == 'asset':
        asset.write_bytes(b'second')
    else:
        monkeypatch.setattr(ex, 'sdk_identity', lambda: {'sdk': 'changed'})
    # Even a caller supplying the new digest cannot reuse old build evidence.
    snapshot, _ = evaluate_workspace_verification(
        task, ex, last_compiled_digest=compute_workspace_digest(ex.snapshot_source_hashes()),
    )
    assert not snapshot.verified_pass and not snapshot.build_succeeded
    assert any('stale' in note for note in snapshot.verification_notes)
    assert ex.controller_verify(task, 2).verified_pass
    assert len(builds) == 2


@pytest.mark.parametrize('path', ['notes.txt', 'extra.hpp', 'dist/old.c'])
def test_reads_not_supplied_in_current_files_keep_content(controller, path):
    ex, _, _ = controller
    ex.sandbox.write_file(path, 'readable reference')
    receipt = ex.execute_tool_call(NormalizedToolCall(
        call_id='read', tool_name='read_file', arguments={'rel_path': path},
    ))
    assert receipt.tool_result.success
    assert ex.latest_observations[-1]['output']['content'] == 'readable reference'


def test_snapshot_matches_copy_including_binary_assets_but_excludes_outputs(controller, tmp_path):
    ex, _, _ = controller
    root = ex.sandbox.workspace_root
    (root / 'asset.bin').write_bytes(b'\x00\xff')
    ex.sandbox.write_file('build/config.h', 'header')
    ex.sandbox.write_file('.private/config.h', 'hidden header')
    ex.sandbox.write_file('dist/output.c', 'output')
    ex.sandbox.write_file('.git/config.txt', 'metadata')
    snapshot = ex.snapshot_source_hashes()
    assert snapshot == ex._copy_build_inputs(tmp_path / 'copy')
    assert {'asset.bin', 'build/config.h', '.private/config.h'} <= snapshot.keys()
    assert not {'dist/output.c', '.git/config.txt'} & snapshot.keys()


@pytest.mark.parametrize('require_behavior', [False, True])
@pytest.mark.parametrize('damage', ['replace', 'delete', 'size', 'outside', 'symlink', 'parent_symlink',
                                   'directory', 'missing_hash', 'bad_layout', 'absolute_path', 'missing_artifacts'])
def test_acceptance_requires_intact_published_fap(controller, tmp_path, monkeypatch, damage, require_behavior):
    ex, task, _ = controller
    task = task.model_copy(update={'require_behavior': require_behavior})
    behavior_calls = []
    monkeypatch.setattr(ex, 'verify_behavior', lambda: behavior_calls.append(True) or {'passed': True})
    ex.sandbox.write_file('logic.c', 'int answer(void){return 42;}')
    assert ex.controller_verify(task, 1).verified_pass
    record = ex.last_build_result['fap_artifacts'][0]
    path = Path(record['path'])
    record['size_bytes'] = path.stat().st_size
    assert ex.build_is_current()
    if damage == 'replace':
        path.write_bytes(b'x' * record['size_bytes'])  # Same size does not satisfy the hash.
    elif damage == 'delete':
        path.unlink()
    elif damage == 'size':
        record['size_bytes'] += 1
    elif damage == 'outside':
        outside = tmp_path / 'outside.fap'
        outside.write_bytes(path.read_bytes())
        record.update(path=str(outside), absolute_path=str(outside))
    elif damage == 'symlink':
        target = path.with_suffix('.saved')
        path.rename(target)
        path.symlink_to(target)
    elif damage == 'parent_symlink':
        original = path.parent
        target = original.with_name('saved')
        original.rename(target)
        original.symlink_to(target, target_is_directory=True)
    elif damage == 'directory':
        path.unlink()
        path.mkdir()
    elif damage == 'missing_hash':
        del record['sha256']
    elif damage == 'bad_layout':
        record['rel_path'] = 'dist/other.fap'
    elif damage == 'absolute_path':
        record['absolute_path'] = str(tmp_path / 'other.fap')
    else:
        ex.last_build_result['fap_artifacts'] = []
    before = len(behavior_calls)
    assert not ex.build_is_current()
    snapshot = ex.controller_verify(task, 2)
    assert not snapshot.verified_pass and not snapshot.build_succeeded
    assert len(behavior_calls) == before  # A host source pass cannot repair a broken deliverable.


def test_artifact_changed_during_behavior_cannot_pass_final_acceptance(controller, monkeypatch):
    ex, task, _ = controller
    ex.sandbox.write_file('logic.c', 'int answer(void){return 42;}')
    assert ex.controller_verify(task, 1).verified_pass
    artifact = Path(ex.last_build_result['fap_artifacts'][0]['path'])

    def source_test_passes_but_deliverable_disappears():
        artifact.unlink()
        return {'passed': True, 'scope': 'host_behavior'}

    monkeypatch.setattr(ex, 'verify_behavior', source_test_passes_but_deliverable_disappears)
    snapshot = ex.controller_verify(task.model_copy(update={'require_behavior': True}), 2)
    assert snapshot.behavioral_verification['passed']  # Preserve the source-level result.
    assert not snapshot.build_succeeded and not snapshot.verified_pass
    assert any('during host behavior' in note for note in snapshot.verification_notes)


def test_legacy_publication_without_optional_metadata_still_valid(controller):
    ex, task, _ = controller
    ex.sandbox.write_file('logic.c', 'int answer(void){return 42;}')
    assert ex.controller_verify(task, 1).verified_pass
    artifact = ex.last_build_result['fap_artifacts'][0]
    artifact.pop('absolute_path', None)
    artifact.pop('size_bytes', None)
    assert ex.build_is_current()
