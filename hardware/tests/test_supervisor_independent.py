"""Independent supervisor adversarial checks; no USB or live model access."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

import pytest
from PIL import Image

from flipper_hardware import HarnessError
from test_policy_independent import IndependentDevice, acceptance_spec
from test_durable_independent import OfflineDevice, REMOTE, ROOT, DECLARED


class AuditProvider:
    def __init__(self, acceptance, *, reject=None, invalid=None, tamper=False):
        self.acceptance = deepcopy(acceptance)
        self.reject = reject
        self.invalid = invalid
        self.tamper = tamper
        self.calls = []

    def complete(self, phase, context, evidence_dir, timeout):
        self.calls.append((phase, deepcopy(context)))
        if phase == 'contract_author':
            answer = {'rationale': 'Bind existing independent expected behavior.', 'acceptance': self.acceptance}
            if self.tamper:
                answer['case'] = {'steps': [], 'assertions': []}
            return answer
        keys = list(context['evidence'])
        if self.invalid == phase:
            keys.append('invented-evidence')
        return {'decision': 'REJECT' if self.reject == phase else 'APPROVE',
                'summary': 'Independent examination of frozen input and evidence.',
                'findings': [{'observation': 'Examined supplied evidence; result remains authoritative.',
                              'evidence': keys[i:i+16]} for i in range(0, len(keys), 16)]}


def _source(tmp_path, spec):
    baseline = deepcopy(spec)
    baseline['version'] = 1
    acceptance = baseline.pop('acceptance')
    (tmp_path / 'baseline.json').write_text(json.dumps(baseline))
    (tmp_path / 'notes.txt').write_text('The OK input must change the sampled center pixel.\n')
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version': 1, 'objective': 'Qualify expected application response and clean up.',
                                    'spec': 'baseline.json', 'context_files': ['notes.txt'],
                                    'budgets': {'model_calls': 6}}))
    return objective, acceptance


def _create(tmp_path, spec):
    from flipper_hardware.supervisor import create_supervisor
    objective, acceptance = _source(tmp_path, spec)
    target = tmp_path / 'supervisor'
    create_supervisor(objective, target)
    return target, acceptance


def _never_device(*args, **kwargs):
    pytest.fail('USB/device factory called before independent approval and validation')


def test_independent_complete_pipeline_freezes_inputs(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    (tmp_path / 'baseline.json').unlink()
    (tmp_path / 'fixture.fap').unlink()
    (tmp_path / 'notes.txt').write_text('Untrusted changed input must not enter runtime.')
    provider = AuditProvider(acceptance)
    device = IndependentDevice()
    result = run_supervisor(directory, provider=provider, device_factory=device.factory)
    assert result['status'] == 'PASS'
    assert result['acceptance_verdict'] == 'PASS'
    assert [phase for phase, _ in provider.calls] == ['contract_author', 'contract_review', 'evidence_review']
    assert 'Untrusted changed input' not in json.dumps(provider.calls)
    assert 'Bind existing independent expected behavior.' not in json.dumps(provider.calls[1][1])
    assert device.events.count('install') == 1
    assert not device.storage and device.application is None


@pytest.mark.parametrize('attack', ['author_changes_baseline', 'author_wrong_binding', 'contract_reject', 'contract_bad_citation'])
def test_independent_rejected_contract_never_claims_device(tmp_path, acceptance_spec, attack):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    if attack == 'author_wrong_binding':
        acceptance['contract']['responsiveness']['assertions'] = [0]
    provider = AuditProvider(acceptance, reject='contract_review' if attack == 'contract_reject' else None,
                             invalid='contract_review' if attack == 'contract_bad_citation' else None,
                             tamper=attack == 'author_changes_baseline')
    result = run_supervisor(directory, provider=provider, device_factory=_never_device)
    assert result['status'] != 'PASS'
    assert not list(directory.rglob('job.sqlite3'))


@pytest.mark.parametrize('review_problem', ['rejected', 'bad_citation'])
def test_evidence_review_cannot_be_missing_or_invalid_for_supervisor_pass(tmp_path, acceptance_spec, review_problem):
    from flipper_hardware.supervisor import run_supervisor, resume_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    provider = AuditProvider(acceptance, reject='evidence_review' if review_problem == 'rejected' else None,
                             invalid='evidence_review' if review_problem == 'bad_citation' else None)
    device = IndependentDevice()
    result = run_supervisor(directory, provider=provider, device_factory=device.factory)
    assert result['status'] != 'PASS'
    assert result['acceptance_verdict'] == 'PASS'
    assert not device.storage
    if review_problem == 'bad_citation':
        correction = AuditProvider(acceptance)
        resumed = resume_supervisor(directory, provider=correction, device_factory=_never_device)
        assert resumed['status'] == 'PASS'
        assert [phase for phase, _ in correction.calls] == ['evidence_review']


def test_model_approval_cannot_upgrade_actual_failed_behavior(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    device = IndependentDevice(ignore_input=True)
    result = run_supervisor(directory, provider=AuditProvider(acceptance), device_factory=device.factory)
    assert result['status'] == 'FAIL'
    assert result['test_verdict'] == result['acceptance_verdict'] == 'FAIL'
    assert not device.storage


def test_changed_frozen_baseline_stops_before_model_or_device(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    baseline = directory / 'inputs' / 'baseline.json'
    baseline.chmod(0o600)
    data = json.loads(baseline.read_text())
    data['case']['assertions'][0]['expected'][0]['value'] = 0
    baseline.write_text(json.dumps(data))
    provider = AuditProvider(acceptance)
    try:
        result = run_supervisor(directory, provider=provider, device_factory=_never_device)
    except (HarnessError, ValueError):
        pass
    else:
        assert result['status'] != 'PASS'
    assert not provider.calls


class PersistentAuditDevice(OfflineDevice):
    """Adds screenshot response to the prior independent filesystem device."""
    def __init__(self, storage, cut=None):
        super().__init__(storage, cut=cut)
        self.identity.update({'hardware.target': '7', 'firmware.target': '7'})
        self.count = 0

    def command(self, name):
        if name in ('loader_info', 'loader info'):
            app = self.loader.read_text() if self.loader.exists() else None
            return {'status': 'ok', 'parsed': {'application': app},
                    'output': f'Application "{app}" is running' if app else 'No application is running'}
        return super().command(name)

    def launch(self, remote):
        self.count = 0
        return super().launch(remote)

    def press(self, key, kind='short'):
        if key == 'ok':
            self.count += 1
            return {'status': 'ok', 'events': [{'event': 'short', 'rpc_status': 0}]}
        return super().press(key, kind)

    def screenshot(self, path):
        image = Image.new('L', (128, 64), 255)
        if self.count:
            image.putpixel((9, 40), 0)
        image.save(path)
        data = path.read_bytes()
        return {'status': 'ok', 'path': str(path), 'sha256': hashlib.sha256(data).hexdigest(),
                'bytes': len(data), 'width': 128, 'height': 64}


def _persistent_input(tmp_path, spec):
    spec = deepcopy(spec)
    spec['app']['remote'] = REMOTE
    spec['case']['steps'][0]['args']['remote'] = REMOTE
    spec['fixture_roots'] = [ROOT]
    spec['cleanup']['files'] = [DECLARED]
    spec['cleanup']['directories'] = [ROOT]
    return _create(tmp_path, spec)


def _kill_run(directory, storage, acceptance, boundary):
    acceptance_path = directory.parent / 'audit-acceptance.json'
    acceptance_path.write_text(json.dumps(acceptance))
    script = '''
import json, os, signal, sys
from pathlib import Path
from flipper_hardware import supervisor
from test_supervisor_independent import AuditProvider, PersistentAuditDevice
path,storage,acceptance,boundary=sys.argv[1:]
def die():
    print(boundary,flush=True)
    os.kill(os.getpid(),signal.SIGKILL)
class Provider(AuditProvider):
    def complete(self,phase,context,evidence_dir,timeout):
        if phase==boundary:
            die()
        return super().complete(phase,context,evidence_dir,timeout)
if boundary=='job_ready':
    original=supervisor.jobs.create_job
    def create(*args,**kwargs):
        original(*args,**kwargs)
        die()
    supervisor.jobs.create_job=create
supervisor.run_supervisor(Path(path),provider=Provider(json.loads(Path(acceptance).read_text())),
                          device_factory=PersistentAuditDevice(Path(storage),cut=boundary).factory)
'''
    process = subprocess.run([sys.executable, '-c', script, str(directory), str(storage), str(acceptance_path), boundary],
                             env={**os.environ, 'PYTHONPATH': str(Path(__file__).parent)},
                             capture_output=True, text=True, timeout=25)
    assert process.returncode == -signal.SIGKILL, (process.stdout, process.stderr)
    assert process.stdout.strip() == boundary


@pytest.mark.parametrize('boundary', ['contract_author', 'job_ready', 'app_started', 'evidence_review'])
def test_abrupt_death_resumes_with_spent_calls_and_single_frozen_job(tmp_path, acceptance_spec, boundary):
    from flipper_hardware.supervisor import resume_supervisor
    directory, acceptance = _persistent_input(tmp_path, acceptance_spec)
    storage = tmp_path / 'device'
    _kill_run(directory, storage, acceptance, boundary)
    jobs_before = list(directory.rglob('job.sqlite3'))
    provider = AuditProvider(acceptance)
    device = PersistentAuditDevice(storage)
    result = resume_supervisor(directory, provider=provider, device_factory=device.factory)
    assert result['status'] == 'PASS'
    jobs_after = list(directory.rglob('job.sqlite3'))
    assert len(jobs_after) == 1
    if jobs_before:
        assert jobs_before == jobs_after
    phases = [phase for phase, _ in provider.calls]
    if boundary != 'contract_author':
        assert 'contract_author' not in phases and 'contract_review' not in phases
    if boundary == 'app_started':
        attempts = result['job']['attempts']
        assert len(attempts) == 2
        assert attempts[0]['state'] == 'INTERRUPTED'
        assert attempts[0]['acceptance']['verdict'] == 'INCOMPLETE'
        assert attempts[1]['acceptance']['verdict'] == 'PASS'
        assert len(result['job']['recoveries']) == 1
    if boundary == 'evidence_review':
        assert phases == ['evidence_review']
        assert 'install' not in device.operations
    assert not device.local(REMOTE).exists() and not device.local(ROOT).exists() and not device.loader.exists()


def test_terminal_resume_does_not_rerun_or_reask_agents(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor, resume_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    device = IndependentDevice()
    assert run_supervisor(directory, provider=AuditProvider(acceptance), device_factory=device.factory)['status'] == 'PASS'
    provider = AuditProvider(acceptance)
    result = resume_supervisor(directory, provider=provider, device_factory=_never_device)
    assert result['status'] == 'PASS'
    assert not provider.calls


def test_changed_approved_contract_stops_before_existing_job_execution(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import resume_supervisor
    directory, acceptance = _persistent_input(tmp_path, acceptance_spec)
    _kill_run(directory, tmp_path / 'device', acceptance, 'job_ready')
    approved = directory / 'inputs' / 'approved-spec.json'
    approved.chmod(0o600)
    value = json.loads(approved.read_text())
    value['acceptance']['contract']['responsiveness']['deadline_ms'] += 1
    approved.write_text(json.dumps(value))
    provider = AuditProvider(acceptance)
    result = resume_supervisor(directory, provider=provider, device_factory=_never_device)
    assert result['status'] != 'PASS'
    assert not provider.calls


def test_interrupted_call_budget_is_not_refunded_on_resume(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import create_supervisor, resume_supervisor
    objective, acceptance = _source(tmp_path, acceptance_spec)
    value = json.loads(objective.read_text())
    value['budgets']['model_calls'] = 3
    objective.write_text(json.dumps(value))
    directory = tmp_path / 'supervisor'
    create_supervisor(objective, directory)
    _kill_run(directory, tmp_path / 'unused-device', acceptance, 'contract_author')
    provider = AuditProvider(acceptance)
    device = IndependentDevice()
    result = resume_supervisor(directory, provider=provider, device_factory=device.factory)
    assert result['status'] != 'PASS'
    assert result['remaining_model_calls'] == 2
    assert [call['state'] for call in result['model_calls']] == ['INTERRUPTED']
    assert not provider.calls
    assert result['acceptance_verdict'] == 'NOT_RUN'
    assert not device.storage
    another = AuditProvider(acceptance)
    result = resume_supervisor(directory, provider=another, device_factory=_never_device)
    assert result['status'] != 'PASS'
    assert result['remaining_model_calls'] == 2 and not another.calls


def test_invalid_author_binding_is_corrected_without_rewriting_expectations(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)

    class Correcting(AuditProvider):
        def complete(self, phase, context, evidence_dir, timeout):
            value = deepcopy(super().complete(phase, context, evidence_dir, timeout))
            if phase == 'contract_author' and sum(p == phase for p, _ in self.calls) == 1:
                value['acceptance']['contract']['responsiveness']['assertions'] = [0, 1]
            return value

    provider = Correcting(acceptance)
    result = run_supervisor(directory, provider=provider, device_factory=IndependentDevice().factory)
    assert result['status'] == 'PASS'
    assert [phase for phase, _ in provider.calls] == ['contract_author', 'contract_author', 'contract_review', 'evidence_review']
    first, second = [context for phase, context in provider.calls if phase == 'contract_author']
    assert second['baseline'] == first['baseline']
    assert second['validation_feedback']
    review = next(context for phase, context in provider.calls if phase == 'contract_review')
    assert 'validation_feedback' not in review
    assert [call['state'] for call in result['model_calls']] == ['ERROR', 'DONE', 'DONE', 'DONE']


def test_persistently_invalid_author_stops_after_two_spent_calls(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)
    acceptance['contract']['responsiveness']['assertions'] = [0, 1]
    provider = AuditProvider(acceptance)
    result = run_supervisor(directory, provider=provider, device_factory=_never_device)
    assert result['status'] != 'PASS'
    assert [phase for phase, _ in provider.calls] == ['contract_author', 'contract_author']
    assert result['remaining_model_calls'] == 4
    assert not list(directory.rglob('job.sqlite3'))


def test_provider_failure_is_not_retried_automatically(tmp_path, acceptance_spec):
    from flipper_hardware.supervisor import run_supervisor
    directory, acceptance = _create(tmp_path, acceptance_spec)

    class Unavailable(AuditProvider):
        def complete(self, phase, context, evidence_dir, timeout):
            self.calls.append((phase, deepcopy(context)))
            raise HarnessError('reasoning_quota', 'Simulated provider usage limit')

    provider = Unavailable(acceptance)
    result = run_supervisor(directory, provider=provider, device_factory=_never_device)
    assert result['status'] != 'PASS'
    assert [phase for phase, _ in provider.calls] == ['contract_author']
    assert result['remaining_model_calls'] == 5
    assert not list(directory.rglob('job.sqlite3'))
