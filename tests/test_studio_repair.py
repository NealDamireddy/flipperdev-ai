"""Deterministic physical-feedback orchestration tests; no model/device/cloud calls."""
from contextlib import contextmanager
import io
import json
from pathlib import Path
import urllib.error
import urllib.request

import pytest

from flipperdev.studio import repair as r
from flipperdev.studio.state import save, read


def failure(sha='original', error=None, verdict='FAIL'):
    return {'job_state': verdict, 'test_verdict': verdict, 'acceptance_verdict': verdict,
            'manifest': {'artifact': {'sha256': sha}},
            'attempts': [{'acceptance': {'verdict': verdict}, 'error': error}]}


def failed_report():
    return {'status': 'FAIL', 'test_verdict': 'FAIL', 'assertions': [
        {'step': 'count_9', 'check': 'counter_count', 'expected': 8, 'observed': 9,
         'status': 'FAIL', 'checked': {'wall': 'ignored'}}], 'cleanup_errors': [],
        'acceptance': {'verdict': 'FAIL', 'checks': [{'id': 'responsiveness', 'status': 'FAIL'}]}}


@pytest.fixture
def replay(tmp_path, monkeypatch):
    directory = tmp_path / 'run'
    verification = directory / 'verification'
    (verification / 'workspace').mkdir(parents=True)
    (verification / 'workspace/main.c').write_text('old source')
    save(directory / 'config.json', {'prompt': 'Immutable original requirements'})
    save(directory / 'result.json', {'total_prompt_tokens': 10, 'total_completion_tokens': 5})
    save(directory / 'build_target.json', {'target': {'build_profile': 'official-1.5.1'}, 'sdk_identity': {'test': True}})
    save(verification / 'supervisor/job/attempts/0001/report.json', failed_report())
    approved = {'version': 2, 'app': {'artifact': 'app.fap', 'sha256': 'original', 'remote': '/ext/apps/a.fap'},
                'case': {'assertions': [{'expected': 8}]}, 'acceptance': {'policy': 'fixed'}}
    save(verification / 'supervisor/inputs/approved-spec.json', approved)
    manifest = {'artifact_sha256': 'original', 'source_digest': 'source0'}
    monkeypatch.setattr(r, 'check_handoff', lambda path: manifest)
    calls = []
    def hardware(self, cli, path, label, *args):
        calls.append(args)
        return failure()
    monkeypatch.setattr(r.RunBudget, 'hardware', hardware)
    @contextmanager
    def endpoint(inference, budget):
        yield inference
    monkeypatch.setattr(r, 'metered_endpoint', endpoint)
    config = {'hardware_cli': '/unused', 'inference': {'model_id': 'the-tuned-model', 'base_url': 'http://127.0.0.1:8766/v1'},
              'repair_policy': {'max_repairs': 2}}
    def first(*args, **kwargs):
        assert args[2] == 'the-tuned-model'
        return {'state': 'FAIL', 'overall_pass': False}
    def build(directory, previous, attempt, packet, budget, inference):
        assert read(attempt / 'failure-evidence.json')['job']['test_verdict'] == 'FAIL'
        workspace = attempt / 'workspace'
        workspace.mkdir()
        (workspace / 'main.c').write_text('corrected by replayed model tools')
        artifact = attempt / 'app.fap'
        artifact.write_bytes(b'new fap')
        return {'sha256': r.sha(artifact.read_bytes()), 'artifact': artifact, 'source_digest': 'source1',
                'workspace': workspace, 'result': {'verified_success': True}}
    monkeypatch.setattr(r, 'require_artifact_profile', lambda *args: {})
    return directory, config, first, build, calls


def test_hardware_failure_model_repair_recompile_retest_pass(replay):
    directory, config, first, build, calls = replay
    order = []
    def repaired(*args):
        order.append('recompile')
        return build(*args)
    def retest(attempt, approved, candidate, *args):
        order.append('retest')
        assert approved['case']['assertions'][0]['expected'] == 8
        return failure(candidate['sha256'], verdict='PASS')
    report = r.run_feedback(directory, config, first_verify=first, build_repair=repaired, retest=retest)
    assert order == ['recompile', 'retest']
    assert report['state'] == 'HARDWARE_PASS' and report['overall_pass']
    assert report['full_request_verification'] == 'NOT_ESTABLISHED'
    assert report['repair_attempts'] == 1
    assert read(directory / 'artifacts.json')[0]['sha256'] == report['attempts'][1]['artifact_sha256']
    assert read(directory / 'config.json')['prompt'] == 'Immutable original requirements'
    assert report['budget']['accounted_tokens'] == 15
    assert report['budget']['estimated_gpu_usd'] is None
    assert report['budget']['cost_tracking'] == 'unknown'


def test_first_hardware_pass_never_repairs(replay):
    directory, config, first, build, calls = replay
    report = r.run_feedback(directory, config, first_verify=lambda *a, **k: {'state': 'PASS', 'overall_pass': True},
                            build_repair=lambda *a: pytest.fail('No repair needed'))
    assert report['overall_pass'] and report['repair_attempts'] == 0
    assert not calls


def repeated_retest(attempt, approved, candidate, *args):
    save(attempt / 'job/attempts/0001/report.json', failed_report())
    return failure(candidate['sha256'])


def test_persistent_failure_stops_on_repeated_evidence(replay):
    directory, config, first, build, calls = replay
    report = r.run_feedback(directory, config, first_verify=first, build_repair=build,
                            retest=repeated_retest)
    assert report['stop_reason'] == 'REPEATED_HARDWARE_FAILURE'
    assert not report['overall_pass'] and report['repair_attempts'] == 1
    assert not (directory / 'artifacts.json').exists()


def test_no_source_progress_cannot_retest(replay):
    directory, config, first, build, calls = replay
    def unchanged(*args):
        return {**build(*args), 'source_digest': 'source0'}
    report = r.run_feedback(directory, config, first_verify=first, build_repair=unchanged,
                            retest=lambda *a: pytest.fail('Source unchanged'))
    assert report['stop_reason'] == 'SOURCE_NON_PROGRESS'


def test_max_repairs_zero_preserves_failure(replay):
    directory, config, first, build, calls = replay
    config['repair_policy']['max_repairs'] = 0
    report = r.run_feedback(directory, config, first_verify=first, build_repair=lambda *a: pytest.fail('Disabled'))
    assert report['stop_reason'] == 'MAX_REPAIRS' and not report['overall_pass']


def test_failed_compile_cannot_reach_hardware(replay):
    directory, config, first, build, calls = replay
    report = r.run_feedback(directory, config, first_verify=first, build_repair=lambda *a: None,
                            retest=lambda *a: pytest.fail('Build failed'))
    assert report['stop_reason'] == 'REPAIR_BUILD_FAILED'
    assert report['repair_attempts'] == 1


@pytest.mark.parametrize('job', [failure(error={'code': 'connection_lost'}), failure(verdict='INTERRUPTED'),
                                  {'job_state': 'FAIL', 'test_verdict': 'NOT_RUN'}])
def test_device_transport_or_incomplete_observations_do_not_trigger_repairs(replay, monkeypatch, job):
    directory, config, first, build, calls = replay
    monkeypatch.setattr(r.RunBudget, 'hardware', lambda *a: job)
    report = r.run_feedback(directory, config, first_verify=first,
                            build_repair=lambda *a: pytest.fail('Transport failure is not implementation evidence'))
    assert report['stop_reason'] == 'NOT_A_CORRECTABLE_IMPLEMENTATION_FAILURE'
    assert not report['overall_pass']


def test_cancellation_prevents_model_or_hardware(replay):
    directory, config, first, build, calls = replay
    (directory / 'cancel').touch()
    report = r.run_feedback(directory, config, first_verify=lambda *a, **k: pytest.fail('Cancelled'))
    assert report['state'] == 'CANCELLED' and not calls


def test_token_budget_exhausted_before_hardware(replay):
    directory, config, first, build, calls = replay
    config['repair_policy']['max_total_tokens'] = 10
    report = r.run_feedback(directory, config, first_verify=lambda *a, **k: pytest.fail('Over budget'))
    assert report['state'] == 'BUDGET_EXHAUSTED' and report['stop_reason'] == 'TOKEN_BUDGET'


def test_expired_deadline_cannot_promote_hardware_success(replay):
    directory, config, first, build, calls = replay
    clock = [0]
    budget = r.RunBudget(directory, r.validate_policy({'max_seconds': 1}), clock=lambda: clock[0])
    def late(*a, **k):
        clock[0] = 2
        return {'state': 'PASS', 'overall_pass': True}
    report = r.run_feedback(directory, config, first_verify=late, budget=budget)
    assert report['state'] == 'BUDGET_EXHAUSTED' and not report['overall_pass']


def test_estimated_gpu_budget_shortens_deadline(tmp_path):
    clock = [0]
    budget = r.RunBudget(tmp_path, r.validate_policy({'gpu_hourly_usd': 3600, 'max_estimated_gpu_usd': 1}), clock=lambda: clock[0])
    clock[0] = 2
    with pytest.raises(r.BudgetStopped):
        budget.check()
    assert budget.snapshot()['estimated_gpu_usd'] == 2
    assert budget.snapshot()['estimated_cost_bound_enforced']


def test_artifact_hash_mismatch_fails_closed(replay, monkeypatch):
    directory, config, first, build, calls = replay
    monkeypatch.setattr(r.RunBudget, 'hardware', lambda *a: failure('wrong-hash'))
    report = r.run_feedback(directory, config, first_verify=first, build_repair=lambda *a: pytest.fail('Wrong artifact'))
    assert report['state'] == 'ERROR' and 'hash mismatch' in report['error']


def test_retest_preserves_all_expectations_and_binds_new_fap(tmp_path):
    artifact = tmp_path / 'app.fap'
    artifact.write_bytes(b'rebuilt fap')
    digest = r.sha(artifact.read_bytes())
    original = {'version': 2, 'app': {'artifact': 'old.fap', 'sha256': 'old', 'remote': '/ext/apps/a.fap'},
                'case': {'assertions': [{'expected': 9}]}, 'acceptance': {'contract': {'deadline_ms': 500}}}
    candidate = {'artifact': artifact, 'sha256': digest}
    class Budget:
        def hardware(self, cli, directory, label, *args):
            if label == 'job-create':
                assert read(tmp_path / 'approved-spec.json')['case'] == original['case']
                return {'job_state': 'READY'}
            return failure(digest, verdict='PASS')
    result = r.frozen_retest(tmp_path, original, candidate, '/unused', None, Budget())
    assert result['test_verdict'] == 'PASS'
    assert r.contract_digest(read(tmp_path / 'approved-spec.json')) == r.contract_digest(original)
    artifact.write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash mismatch'):
        r.frozen_retest(tmp_path, original, candidate, '/unused', None, Budget())


@pytest.mark.parametrize('policy', [{'max_repairs': -1}, {'max_repairs': True}, {'max_seconds': 0},
                                    {'max_total_tokens': '100'}, {'gpu_hourly_usd': float('nan')}, {'foo': 1}])
def test_invalid_policy_rejected(policy):
    with pytest.raises(ValueError):
        r.validate_policy(policy)


def test_meter_reserves_before_provider_and_refunds_measured_usage(tmp_path, monkeypatch):
    inference = {'base_url': 'http://127.0.0.1:8766/v1', 'model_id': 'tuned', 'api_key_env': None}
    budget = r.RunBudget(tmp_path, r.validate_policy({'max_total_tokens': 400}))
    requests = []
    def upstream(request, timeout):
        requests.append(json.loads(request.data))
        return io.BytesIO(json.dumps({'choices': [], 'usage': {'prompt_tokens': 5, 'completion_tokens': 3}}).encode())
    monkeypatch.setattr(r, 'open_endpoint', upstream)
    with r.metered_endpoint(inference, budget) as local:
        def call(content, maximum=20):
            raw = json.dumps({'model': 'tuned', 'messages': [{'role': 'user', 'content': content}], 'max_tokens': maximum}).encode()
            return urllib.request.urlopen(urllib.request.Request(local['base_url'] + '/chat/completions', data=raw), timeout=2)
        with call('small') as response:
            assert response.status == 200
        assert budget.tokens == 8
        with pytest.raises(urllib.error.HTTPError) as denied:
            call('x' * 500)
        assert denied.value.code == 429
    assert len(requests) == 1
    assert budget.reason == 'TOKEN_BUDGET'


def test_failure_signature_ignores_artifact_paths_and_time_but_tracks_failed_assertion(tmp_path):
    path = tmp_path / 'job/attempts/0001/report.json'
    report = failed_report()
    save(path, report)
    first = r.failure_signature(failure('first'), r.failure_packet(tmp_path, failure('first')))
    report['assertions'][0]['checked'] = {'wall': 'different'}
    report['artifacts'] = [{'path': '/new/path'}]
    save(path, report)
    assert r.failure_signature(failure('second'), r.failure_packet(tmp_path, failure('second'))) == first
    report['assertions'][0]['step'] = 'different_assertion'
    save(path, report)
    assert r.failure_signature(failure('second'), r.failure_packet(tmp_path, failure('second'))) != first


@pytest.mark.parametrize('value', [False, 0, '', []])
def test_falsy_non_policy_is_rejected(value):
    with pytest.raises(ValueError):
        r.validate_policy(value)


@pytest.mark.ufbt
def test_replayed_model_repairs_real_source_and_compiles_official_sdk(tmp_path, monkeypatch):
    import os
    from flipperdev.harness.controller import ControllerWorkflowExecutor
    from flipperdev.harness.model_contract import ModelTurnResponse, NormalizedToolCall, TerminationReason, TokenUsage
    from flipperdev.studio.worker import JournalAdapter
    from flipperdev.studio.state import ROOT
    from flipperdev.verification.build_profiles import configured_target
    if not os.environ.get('FLIPPER_OFFICIAL_UFBT_STATE_DIR'):
        pytest.skip('Explicit installed Official SDK required')
    target = configured_target('official-1.5.1')
    directory = tmp_path / 'real-repair'
    previous = directory / 'original-source'
    previous.mkdir(parents=True)
    example = ROOT / 'hardware/examples/counter_app'
    shutil = __import__('shutil')
    shutil.copyfile(example / 'application.fam', previous / 'application.fam')
    source = (example / 'counter.c').read_text().replace('state.count < 8', 'state.count < 9')
    (previous / 'counter.c').write_text(source)
    probe = ControllerWorkflowExecutor(previous, app_id='hw_verify_counter', behavior_suite=None, evidence_dir=directory / 'probe',
        ufbt_state_dir=Path(target['sdk_state_dir']), build_profile=target['build_profile'], enable_rag=False)
    try:
        identity = probe.sdk_identity()
    finally:
        probe.close()
    save(directory / 'config.json', {'id': 'f' * 32, 'title': 'Bounded counter', 'prompt': 'Counter must clamp at eight cells.'})
    save(directory / 'build_target.json', {'target': target, 'sdk_identity': identity})
    attempt = directory / 'verification/repairs/0001'
    attempt.mkdir(parents=True)
    packet = {'job': failure(), 'report': failed_report(), 'failure_observations': failed_report()['assertions']}
    seen = []
    def response(self, request):
        seen.append(request)
        assert 'Counter must clamp at eight cells.' in request.messages[1].content
        assert 'count_9' in request.messages[1].content
        if len(seen) == 1:
            return ModelTurnResponse(provider_name='recorded_qwen', model_id='recorded-tuned',
                termination_reason=TerminationReason.TOOL_CALL, usage=TokenUsage(prompt_tokens=20, completion_tokens=10),
                tool_calls=[NormalizedToolCall(call_id='targeted-repair', tool_name='patch_source', arguments={
                    'rel_path': 'counter.c', 'expected_sha256': r.sha(source.encode()),
                    'old_text': 'state.count < 9', 'new_text': 'state.count < 8'})])
        return ModelTurnResponse(provider_name='recorded_qwen', model_id='recorded-tuned',
            termination_reason=TerminationReason.COMPLETE, assistant_text='Repair compiled; hardware retest still required.',
            usage=TokenUsage(prompt_tokens=20, completion_tokens=10))
    monkeypatch.setattr(JournalAdapter, 'generate_turn', response)
    budget = r.RunBudget(directory, r.validate_policy({'max_seconds': 300}))
    candidate = r.repair_build(directory, previous, attempt, packet, budget,
        {'base_url': 'http://127.0.0.1:1/v1', 'model_id': 'recorded-tuned', 'qwen': True})
    assert candidate is not None, read(attempt / 'result.json')
    assert 'state.count < 8' in (candidate['workspace'] / 'counter.c').read_text()
    assert r.sha(candidate['artifact'].read_bytes()) == candidate['sha256']
    assert candidate['result']['controller_builds'] >= 1
    assert candidate['result']['final_verification']['build_succeeded']
    assert candidate['result']['final_verification']['verification_scope'] == 'build_and_static_only'
    assert (attempt / 'evidence/trace.jsonl').is_file()


def test_cancellation_interrupts_active_hardware_child_and_preserves_receipt(tmp_path):
    import sys
    import threading
    import time
    budget = r.RunBudget(tmp_path, r.validate_policy())
    timer = threading.Timer(0.05, lambda: (tmp_path / 'cancel').touch())
    timer.start()
    started = time.monotonic()
    try:
        with pytest.raises(r.BudgetStopped, match='CANCELLED'):
            budget.hardware(sys.executable, tmp_path, 'cancelled-device', '-c', 'import time; time.sleep(30)')
    finally:
        timer.cancel()
    assert time.monotonic() - started < 3
    assert read(tmp_path / 'cancelled-device.process.json')['interrupted']
    assert (tmp_path / 'cancelled-device.stderr.txt').exists()


def test_deadline_interrupts_local_compiler_work(tmp_path):
    import time
    budget = r.RunBudget(tmp_path, r.validate_policy({'max_seconds': 1}))
    budget.started -= 0.95
    with pytest.raises(r._BudgetInterrupt, match='TIME_OR_ESTIMATED_COST_BUDGET'):
        with r.interruptible_work(budget):
            time.sleep(10)


def test_meter_missing_usage_retains_conservative_reservation(tmp_path, monkeypatch):
    inference = {'base_url': 'http://127.0.0.1:8766/v1', 'model_id': 'tuned', 'api_key_env': None}
    budget = r.RunBudget(tmp_path, r.validate_policy())
    monkeypatch.setattr(r, 'open_endpoint', lambda *a, **k: io.BytesIO(b'{"choices":[]}'))
    raw = json.dumps({'model': 'tuned', 'messages': [{'role': 'user', 'content': 'request'}], 'max_tokens': 20}).encode()
    with r.metered_endpoint(inference, budget) as local:
        with urllib.request.urlopen(urllib.request.Request(local['base_url'] + '/chat/completions', data=raw), timeout=2):
            pass
    assert budget.tokens == len(raw) + 20


def test_usage_overshoot_cannot_promote_success(replay):
    directory, config, first, build, calls = replay
    budget = r.RunBudget(directory, r.validate_policy({'max_total_tokens': 100}))
    def overshoot(*args, **kwargs):
        budget.tokens = 101
        return {'state': 'PASS', 'overall_pass': True}
    report = r.run_feedback(directory, config, first_verify=overshoot, budget=budget)
    assert report['state'] == 'BUDGET_EXHAUSTED'
    assert not report['overall_pass']


def test_original_requirement_mutation_cannot_reach_repair_model(replay):
    directory, config, first, build, calls = replay
    verification = directory / 'verification'
    (verification / 'handoff').mkdir()
    (verification / 'handoff/requirements.txt').write_text('Frozen original requirement')
    attempt = verification / 'repairs/0001'
    attempt.mkdir(parents=True)
    with pytest.raises(ValueError, match='Original requirements changed'):
        r.repair_build(directory, verification / 'workspace', attempt, {},
            r.RunBudget(directory, r.validate_policy()), config['inference'])
