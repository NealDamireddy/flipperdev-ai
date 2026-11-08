"""Hardware requests bind immutable artifacts and require separate execution consent."""
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from flipperdev.studio import verification as v
from flipperdev.studio.state import save, read
from flipperdev.harness.agent_loop import AgentRunResult, VerifiedOutcomeSnapshot, StopReason, compute_workspace_digest
from flipperdev.verification.build_profiles import profile_spec


def prepared_run(tmp_path, monkeypatch):
    monkeypatch.setattr(v, 'ROOT', tmp_path)
    run = tmp_path / 'run'
    run.mkdir()
    workspace = run / 'workspace'
    workspace.mkdir()
    (workspace / 'main.c').write_text('int main(void) { return 0; }')
    hashes = {'main.c': hashlib.sha256((workspace / 'main.c').read_bytes()).hexdigest()}
    artifact = run / 'app.fap'
    artifact.write_bytes(b'test-fap')
    sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
    target = {**profile_spec('official-1.5.1'), 'sdk_state_dir': str(tmp_path)}
    save(run / 'config.json', {'id': 'a'*32, 'title': 'Counter', 'prompt': 'Counter requirements', 'build_target': target,
        'inference': {'base_url': 'http://127.0.0.1:8766/v1', 'model_id': 'flipper-tuned', 'qwen': True, 'api_key_env': None}})
    save(run / 'status.json', {'state': 'passed', 'verified_success': True})
    save(run / 'build_target.json', {'target': target, 'sdk_identity': {'identity': 'test'}})
    result = AgentRunResult(task_id='a'*32, provider_name='test', model_id='test', stop_reason=StopReason.COMPLETED_VERIFIED,
        verified_success=True, iterations_used=1, tool_calls_used=1, repair_iterations_used=0, total_prompt_tokens=1,
        total_completion_tokens=1, total_elapsed_ms=1, trace_jsonl_path='', trace_summary_path='',
        final_verification=VerifiedOutcomeSnapshot(verified_pass=True, build_succeeded=True,
            workspace_source_digest=compute_workspace_digest(hashes), fap_artifacts=[{'absolute_path': str(artifact), 'sha256': sha}]))
    save(run / 'result.json', result.model_dump(mode='json'))
    monkeypatch.setattr(v, 'ControllerWorkflowExecutor', lambda *a, **k: SimpleNamespace(
        sdk_identity=lambda: {}, snapshot_source_hashes=lambda: hashes, close=lambda: None))
    monkeypatch.setattr(v, 'hardware_cli', lambda: Path('/unused/hardware-cli'))
    monkeypatch.setattr(v, 'hardware', lambda *a: {'status': 'OK'})
    monkeypatch.setattr('flipperdev.harness.integrated.require_artifact_profile', lambda *a: {'api_version': '88.2', 'hw_target': 'f7'})
    baseline = tmp_path / 'baseline.json'
    save(baseline, {'version': 1, 'app': {'remote': '/ext/apps/Tools/test.fap'}, 'case': {'steps': []}})
    return run, baseline


def test_prepare_is_offline_immutable_and_does_not_change_build_status(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    request = v.prepare_request(run, {'baseline_path': str(baseline)})
    assert request['state'] == 'AWAITING_AUTHORIZATION'
    assert read(run / 'status.json')['state'] == 'passed'
    assert v.check_handoff(run / 'verification')['artifact_sha256'] == request['artifact_sha256']
    assert not (run / 'verification/authorization.json').exists()
    with pytest.raises(ValueError, match='already exists'):
        v.prepare_request(run, {'baseline_path': str(baseline)})
    with pytest.raises(ValueError, match='Explicit'):
        v.launch_verification(run, {'confirm_hardware': 'true'})


def test_stale_source_or_artifact_cannot_prepare(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    (run / 'app.fap').write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash mismatch'):
        v.prepare_request(run, {'baseline_path': str(baseline)})
    assert not (run / 'verification').exists()
    assert not list(run.glob('.verification-*'))


def test_unready_endpoint_does_not_authorize_hardware(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    v.prepare_request(run, {'baseline_path': str(baseline)})
    monkeypatch.setattr(v, 'check_ready', lambda config: {'ready': False, 'error': 'offline'})
    with pytest.raises(ValueError, match='offline'):
        v.launch_verification(run, {'confirm_hardware': True})
    assert read(run / 'verification/status.json')['state'] == 'AWAITING_AUTHORIZATION'
    assert not (run / 'verification/authorization.json').exists()


def test_authorized_worker_uses_exact_tuned_provider_and_preserves_build_result(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    v.prepare_request(run, {'baseline_path': str(baseline)})
    monkeypatch.setattr(v, 'check_ready', lambda config: {'ready': True})
    v.launch_verification(run, {'confirm_hardware': True})
    calls = []
    def verify(*args, **kwargs):
        calls.append((args, kwargs))
        save(args[0] / 'status.json', {'state': 'PASS', 'overall_pass': True})
        return {'state': 'PASS'}
    monkeypatch.setattr(v, 'verify', verify)
    v.run(run)
    assert calls[0][0][2] == 'flipper-tuned'
    assert calls[0][1]['provider'] == 'chat-endpoint'
    assert read(run / 'status.json')['state'] == 'passed'
    assert read(run / 'verification/status.json')['overall_pass']
    with pytest.raises(ValueError, match='Only a prepared'):
        v.launch_verification(run, {'confirm_hardware': True})


def test_authorization_hash_must_match_frozen_manifest(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    v.prepare_request(run, {'baseline_path': str(baseline)})
    config = read(run / 'verification/config.json')
    config['artifact_sha256'] = '0'*64
    save(run / 'verification/config.json', config)
    with pytest.raises(ValueError, match='bind'):
        v.launch_verification(run, {'confirm_hardware': True})
    save(run / 'verification/authorization.json', {'authorized': True, 'artifact_sha256': '0'*64})
    save(run / 'verification/status.json', {'state': 'starting', 'overall_pass': False})
    monkeypatch.setattr(v, 'verify', lambda *a, **k: pytest.fail('Must not execute hardware'))
    v.run(run)
    assert read(run / 'verification/status.json')['state'] == 'ERROR'


def test_dead_verification_worker_is_interrupted(tmp_path, monkeypatch):
    save(tmp_path / 'verification/status.json', {'state': 'VERIFYING', 'overall_pass': False})
    monkeypatch.setattr(v, 'alive', lambda pid: False)
    assert v.verification_status(tmp_path)['state'] == 'INTERRUPTED'


def test_authorization_cannot_be_replayed_by_duplicate_workers(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    v.prepare_request(run, {'baseline_path': str(baseline)})
    monkeypatch.setattr(v, 'check_ready', lambda config: {'ready': True})
    v.launch_verification(run, {'confirm_hardware': True})
    calls = []

    def verify(*args, **kwargs):
        calls.append(args)
        # Simulate a duplicate while the initial worker is executing.
        v.run(run)
        save(args[0] / 'status.json', {'state': 'PASS', 'overall_pass': True})
        return {'state': 'PASS'}

    monkeypatch.setattr(v, 'verify', verify)
    v.run(run)
    v.run(run)
    assert len(calls) == 1
    assert read(run / 'verification/status.json') == {'state': 'PASS', 'overall_pass': True}


@pytest.mark.parametrize('changed', ['config', 'handoff'])
def test_authorization_binds_configuration_and_entire_handoff(tmp_path, monkeypatch, changed):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    v.prepare_request(run, {'baseline_path': str(baseline)})
    monkeypatch.setattr(v, 'check_ready', lambda config: {'ready': True})
    v.launch_verification(run, {'confirm_hardware': True})
    verification = run / 'verification'
    if changed == 'config':
        config = read(verification / 'config.json')
        config['inference']['model_id'] = 'different-model'
        save(verification / 'config.json', config)
    else:
        # Updating both a handoff input and its manifest must still invalidate
        # the operator's earlier authorization.
        (verification / 'handoff/requirements.txt').write_text('weakened requirements')
        manifest = read(verification / 'handoff.json')
        manifest['files']['requirements.txt'] = hashlib.sha256(b'weakened requirements').hexdigest()
        save(verification / 'handoff.json', manifest)
    monkeypatch.setattr(v, 'verify', lambda *a, **k: pytest.fail('Must not execute hardware'))
    v.run(run)
    status = read(verification / 'status.json')
    assert status['state'] == 'ERROR'
    assert 'handoff changed' in status['error']


def test_different_runs_cannot_execute_hardware_concurrently(tmp_path, monkeypatch):
    first_root, second_root = tmp_path / 'first', tmp_path / 'second'
    first_root.mkdir()
    second_root.mkdir()
    first, baseline = prepared_run(first_root, monkeypatch)
    second, other_baseline = prepared_run(second_root, monkeypatch)
    # Both independently configured Studio states use the same device lock.
    monkeypatch.setattr(v, 'ROOT', tmp_path)
    monkeypatch.setattr(v, 'check_ready', lambda config: {'ready': True})
    for run, plan in ((first, baseline), (second, other_baseline)):
        v.prepare_request(run, {'baseline_path': str(plan)})
        v.launch_verification(run, {'confirm_hardware': True})
    calls = []

    def verify(*args, **kwargs):
        calls.append(args)
        v.run(second)
        save(args[0] / 'status.json', {'state': 'PASS', 'overall_pass': True})
        return {'state': 'PASS'}

    monkeypatch.setattr(v, 'verify', verify)
    v.run(first)
    assert len(calls) == 1
    status = read(second / 'verification/status.json')
    assert status['state'] == 'ERROR'
    assert 'Another Studio hardware verification' in status['error']


def test_source_mutation_during_freeze_rejects_request(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)

    def validate(*args):
        (run / 'workspace/main.c').write_text('changed after snapshot')
        return {'status': 'OK'}

    monkeypatch.setattr(v, 'hardware', validate)
    with pytest.raises(ValueError, match='Source changed while freezing'):
        v.prepare_request(run, {'baseline_path': str(baseline)})
    assert not (run / 'verification').exists()
    assert not list(run.glob('.verification-*'))


def test_copied_relative_project_baseline_validates_exact_rebound_artifact(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    original = read(baseline)
    original['app']['project'] = '../../../not-present-after-copy'
    original['case']['assertions'] = [{'step': 'screen', 'expected': 8}]
    save(baseline, original)
    calls = []
    def validate(cli, staging, label, command, path):
        bound = read(path)
        calls.append(bound)
        assert command == 'validate'
        assert 'project' not in bound['app']
        assert (path.parent / bound['app']['artifact']).read_bytes() == b'test-fap'
        assert bound['case'] == original['case']
        return {'status': 'OK'}
    monkeypatch.setattr(v, 'hardware', validate)
    v.prepare_request(run, {'baseline_path': str(baseline)})
    assert len(calls) == 1
    assert read(baseline) == original


def test_invalid_rebound_baseline_leaves_no_prepared_request(tmp_path, monkeypatch):
    run, baseline = prepared_run(tmp_path, monkeypatch)
    monkeypatch.setattr(v, 'hardware', lambda *args: {'status': 'ERROR'})
    with pytest.raises(ValueError, match='baseline is invalid'):
        v.prepare_request(run, {'baseline_path': str(baseline)})
    assert not (run / 'verification').exists()
    assert not list(run.glob('.verification-*'))
