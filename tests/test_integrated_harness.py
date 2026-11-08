import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from flipperdev.harness import integrated
from flipperdev.harness.agent_loop import CodingTaskSpec
from flipperdev.harness.model_contract import ModelTurnResponse, NormalizedToolCall, TerminationReason
from flipperdev.verification.build_profiles import profile_spec

ROOT = Path(__file__).resolve().parents[1]


def staged(tmp_path, monkeypatch):
    monkeypatch.setattr(integrated, 'require_artifact_profile', lambda raw, profile: {'api_version': '88.2', 'hw_target': 'f7'})
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    (workspace / 'main.c').write_text('int example;')
    artifact = tmp_path / 'built.fap'
    artifact.write_bytes(b'exact generated artifact')
    result = SimpleNamespace(verified_success=True, final_verification=SimpleNamespace(
        fap_artifacts=[{'path': str(artifact), 'sha256': integrated.sha(artifact.read_bytes())}],
        workspace_source_digest='source-digest'))
    baseline = json.loads((ROOT / 'examples/integration/counter/baseline.verify.json').read_text())
    task = CodingTaskSpec.model_validate_json((ROOT / 'examples/integration/counter/task.json').read_text())
    return result, baseline, task


def test_handoff_replaces_source_build_with_exact_artifact_and_keeps_expectations(tmp_path, monkeypatch):
    result, baseline, task = staged(tmp_path, monkeypatch)
    manifest = integrated.stage_handoff(tmp_path, result, baseline, profile_spec('official-1.5.1'), task)
    frozen = integrated.read(tmp_path / 'handoff/baseline.json')
    assert 'project' not in frozen['app']
    assert frozen['app']['sha256'] == manifest['artifact_sha256']
    assert frozen['case'] == baseline['case']
    assert frozen['cleanup'] == baseline['cleanup']
    assert manifest['hardware'] == 'NOT_RUN'
    assert integrated.check_handoff(tmp_path) == manifest
    (tmp_path / 'handoff/app.fap').write_bytes(b'replaced artifact')
    with pytest.raises(ValueError, match='Frozen handoff changed'):
        integrated.check_handoff(tmp_path)


def test_stale_artifact_never_reaches_hardware(tmp_path, monkeypatch):
    result, baseline, task = staged(tmp_path, monkeypatch)
    (tmp_path / 'built.fap').write_bytes(b'changed after compilation')
    with pytest.raises(ValueError, match='hash changed'):
        integrated.stage_handoff(tmp_path, result, baseline, profile_spec('official-1.5.1'), task)
    assert not (tmp_path / 'handoff').exists()


@pytest.mark.parametrize('field,value', [('supervisor_state','REJECTED'), ('test_verdict','FAIL'), ('acceptance_verdict','ERROR')])
def test_review_cannot_promote_failed_or_incomplete_hardware(field, value):
    result = {'supervisor_state':'PASS','test_verdict':'PASS','acceptance_verdict':'PASS','job_binding':{'artifact_sha256':'exact'}}
    manifest = {'artifact_sha256':'exact'}
    assert integrated.overall_pass(result, manifest)
    result[field] = value
    assert not integrated.overall_pass(result, manifest)


def test_another_artifact_pass_cannot_complete_this_run():
    result = {'supervisor_state':'PASS','test_verdict':'PASS','acceptance_verdict':'PASS','job_binding':{'artifact_sha256':'other'}}
    assert not integrated.overall_pass(result, {'artifact_sha256':'expected'})


@pytest.mark.ufbt
@pytest.mark.skipif(not os.environ.get('FLIPPER_OFFICIAL_UFBT_STATE_DIR'), reason='Provisioned Official SDK required')
def test_replayed_model_real_compiler_and_real_supervisor_creation(tmp_path, monkeypatch):
    def replay(self, request):
        state = json.loads(request.messages[-1].content.split('\n',1)[1])
        old = next(f for f in state['current_files'] if f['rel_path'] == 'main.c')
        source = (ROOT / 'hardware/examples/counter_app/counter.c').read_text().replace('hw_verify_counter_app', 'integration_counter_app')
        return ModelTurnResponse(provider_name='test', model_id='replay', termination_reason=TerminationReason.TOOL_CALL,
            tool_calls=[NormalizedToolCall(call_id='source', tool_name='write_source', arguments={
                'rel_path':'main.c','expected_sha256':old['sha256'],'content':source})])
    monkeypatch.setattr(integrated.RecordedModel, 'generate_turn', replay)
    directory = tmp_path / 'run'
    cli = ROOT / 'hardware/.venv/bin/flipper-hw'
    args = SimpleNamespace(run_dir=directory, task=ROOT/'examples/integration/counter/task.json',
        baseline=ROOT/'examples/integration/counter/baseline.verify.json', hardware_cli=cli,
        base_url='http://127.0.0.1:8766/v1', model_id='replayed', check=False, build_only=False)
    monkeypatch.setattr(integrated, 'verify', lambda *a, **kw: pytest.fail('Hardware requires explicit authorization'))
    assert integrated.build(args)['state'] == 'BUILT'
    manifest = integrated.check_handoff(directory)
    created = integrated.hardware(cli, directory, 'create-test', 'supervisor-create', directory/'handoff/objective.json',
                                  '--supervisor-dir', directory/'supervisor')
    assert created['supervisor_state'] == 'READY', created
    frozen = json.loads((directory/'supervisor/inputs/controller.json').read_text())
    assert manifest['artifact_sha256'] in json.dumps(frozen)
    assert not integrated.read(directory/'status.json')['overall_pass']


def test_tuned_verifier_routing_has_no_codex_dependency(tmp_path, monkeypatch):
    manifest = {'artifact_sha256': 'exact'}
    monkeypatch.setattr(integrated, 'check_handoff', lambda directory: manifest)
    calls = []

    def fake_hardware(cli, directory, label, *args):
        calls.append(args)
        if args[0] == 'supervisor-create':
            return {'supervisor_state': 'READY'}
        return {'supervisor_state': 'PASS', 'test_verdict': 'PASS', 'acceptance_verdict': 'PASS',
                'job_binding': {'artifact_sha256': 'exact'}}

    monkeypatch.setattr(integrated, 'hardware', fake_hardware)
    result = integrated.verify(tmp_path, Path('hardware-cli'))
    assert result['overall_pass']
    invocation = calls[-1]
    assert invocation[0] == 'supervisor-run'
    assert invocation[invocation.index('--provider') + 1] == 'chat-endpoint'
    assert invocation[invocation.index('--model') + 1] == 'flipper-tuned'
    assert '--codex' not in invocation


def test_endpoint_error_never_becomes_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(integrated, 'check_handoff', lambda directory: {'artifact_sha256': 'exact'})

    def failed_hardware(cli, directory, label, *args):
        return {'supervisor_state': 'READY'} if args[0] == 'supervisor-create' else {
            'supervisor_state': 'MODEL_ERROR', 'error': {'code': 'reasoning_endpoint'}}

    monkeypatch.setattr(integrated, 'hardware', failed_hardware)
    result = integrated.verify(tmp_path, Path('hardware-cli'))
    assert not result['overall_pass']
    assert result['hardware_test'] == 'NOT_RUN'
    assert result['state'] == 'MODEL_ERROR'


def test_bridge_lexical_tools_exclude_frontier_and_mark_sdk_authority(tmp_path, monkeypatch):
    from flipperdev.harness.controller import ControllerWorkflowExecutor
    from flipperdev.harness.model_contract import ConversationMessage, Role
    monkeypatch.setattr(ControllerWorkflowExecutor, 'model_messages', lambda self, messages: [
        ConversationMessage(role=Role.SYSTEM, content='Existing controller instructions')])
    executor = object.__new__(integrated.IntegratedWorkflowExecutor)
    executor.frontier = None
    names = {spec.name for spec in executor.get_tool_specs(True)}
    assert {'search_api_symbols', 'search_firmware_docs'} <= names
    assert 'ask_frontier' not in names
    prompt = executor.model_messages([])[0].content
    assert 'Momentum API87.1' in prompt and 'Official SDK headers are authoritative' in prompt
