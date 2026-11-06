"""Supervisor replay, process ownership, and bounded model failure checks."""

from copy import deepcopy
import json
from pathlib import Path

import pytest

from flipper_hardware import supervisor
from flipper_hardware.errors import HarnessError
from test_policy_independent import IndependentDevice, acceptance_spec


class Roles:
    def __init__(self, acceptance):
        self.acceptance = deepcopy(acceptance)
        self.phases = []

    def complete(self, phase, context, evidence_dir, timeout):
        self.phases.append(phase)
        if phase == 'contract_author':
            return {'rationale': 'Bind existing immutable pixel observations.', 'acceptance': self.acceptance}
        return {'decision': 'APPROVE', 'summary': 'Evidence supports the frozen contract and observations.',
                'findings': [{'observation': 'Examined this evidence.', 'evidence': [key]}
                             for key in context['evidence']]}


def create(tmp_path, spec, *, budget=6):
    baseline = deepcopy(spec)
    baseline['version'] = 1
    acceptance = baseline.pop('acceptance')
    (tmp_path / 'baseline.json').write_text(json.dumps(baseline))
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version': 1, 'objective': 'Verify application behavior.',
                                    'spec': 'baseline.json', 'budgets': {'model_calls': budget}}))
    directory = tmp_path / 'supervisor'
    supervisor.create_supervisor(objective, directory)
    return directory, acceptance


def no_device(*args, **kwargs):
    pytest.fail('device accessed before validation and approval')


def test_insufficient_role_budget_rejected_before_calls(tmp_path, acceptance_spec):
    with pytest.raises(ValueError, match='at least three'):
        create(tmp_path, acceptance_spec, budget=2)


def test_model_failures_spend_budget_and_retain_invalid_responses(tmp_path, acceptance_spec):
    directory, acceptance = create(tmp_path, acceptance_spec, budget=6)

    class Invalid(Roles):
        def complete(self, phase, context, evidence_dir, timeout):
            self.phases.append(phase)
            return {'rationale': 'Invalid author cannot add arbitrary members.', 'case': {}}

    provider = Invalid(acceptance)
    for i, operation in enumerate([supervisor.run_supervisor, supervisor.resume_supervisor,
                                   supervisor.resume_supervisor, supervisor.resume_supervisor], 1):
        result = operation(directory, provider=provider, device_factory=no_device)
        assert result['status'] == 'ERROR'
        assert len(result['model_calls']) == 2
        assert all(call['state'] == 'ERROR' for call in result['model_calls'])
    assert len(provider.phases) == 2
    assert len(list(directory.glob('model-*.response.json'))) == 2
    assert result['error']['code'] == 'author_attempt_budget_exhausted'
    assert not (directory / 'job').exists()


def test_completed_author_response_replayed_after_publish_interruption(tmp_path, acceptance_spec, monkeypatch):
    directory, acceptance = create(tmp_path, acceptance_spec)
    provider = Roles(acceptance)
    checkpoint = supervisor._checkpoint

    def stop_before_publish(store, state, phase, error=None):
        if phase == 'AUTHORED':
            raise SystemExit('simulate process death after completed author response')
        return checkpoint(store, state, phase, error)

    monkeypatch.setattr(supervisor, '_checkpoint', stop_before_publish)
    with pytest.raises(SystemExit):
        supervisor.run_supervisor(directory, provider=provider, device_factory=no_device)
    snapshot = supervisor.supervisor_status(directory)
    assert snapshot['supervisor_state'] == 'INTERRUPTED'
    assert snapshot['model_calls'][0]['state'] == 'DONE'
    monkeypatch.setattr(supervisor, '_checkpoint', checkpoint)
    device = IndependentDevice()
    resumed = supervisor.resume_supervisor(directory, provider=provider, device_factory=device.factory)
    assert resumed['status'] == 'PASS'
    assert provider.phases == ['contract_author', 'contract_review', 'evidence_review']
    assert len(resumed['model_calls']) == 3
    assert device.events.count('install') == 1


def test_provider_cannot_mutate_shared_plan_or_citation_context(tmp_path, acceptance_spec):
    directory, acceptance = create(tmp_path, acceptance_spec)

    class Mutating(Roles):
        def complete(self, phase, context, evidence_dir, timeout):
            answer = super().complete(phase, context, evidence_dir, timeout)
            if phase == 'contract_author':
                context['baseline']['case']['assertions'][0]['expected'][0]['value'] = 0
            else:
                context['evidence'].clear()
            return answer

    result = supervisor.run_supervisor(directory, provider=Mutating(acceptance), device_factory=IndependentDevice().factory)
    assert result['status'] == 'PASS'
    approved = json.loads((directory / 'inputs/approved-spec.json').read_text())
    assert approved['case']['assertions'][0]['expected'][0]['value'] == 255


def test_owner_blocks_second_supervisor_process(tmp_path, acceptance_spec):
    directory, _ = create(tmp_path, acceptance_spec)
    store = supervisor.SupervisorStore(directory)
    with store.lease(exclusive=True):
        with pytest.raises(HarnessError, match='Another process owns'):
            supervisor.run_supervisor(directory, provider=object(), device_factory=no_device)
        status = supervisor.supervisor_status(directory)
        assert status['active'] is True


def test_cli_exposes_supervisor_without_changing_other_commands():
    from flipper_hardware.cli import _parser
    parser = _parser()
    args = parser.parse_args(['supervisor-create', 'objective.json', '--supervisor-dir', 'out'])
    assert args.supervisor_dir == Path('out')
    args = parser.parse_args(['supervisor-resume', 'out', '--model', 'chosen-model'])
    assert args.model == 'chosen-model'
    assert parser.parse_args(['policies']).operation == 'policies'


def test_author_validation_correction_reserves_mandatory_review_budget(tmp_path, acceptance_spec):
    directory, acceptance = create(tmp_path, acceptance_spec, budget=3)

    class Invalid(Roles):
        def complete(self, phase, context, evidence_dir, timeout):
            answer = deepcopy(super().complete(phase, context, evidence_dir, timeout))
            answer['acceptance']['contract']['responsiveness']['assertions'] = [0, 1]
            return answer

    provider = Invalid(acceptance)
    result = supervisor.run_supervisor(directory, provider=provider, device_factory=no_device)
    assert result['status'] == 'ERROR'
    assert result['error']['code'] == 'model_budget_reserved'
    assert len(result['model_calls']) == 1
    assert result['remaining_model_calls'] == 2
    assert not (directory / 'job').exists()


def test_provider_error_is_not_automatically_retried(tmp_path, acceptance_spec):
    directory, acceptance = create(tmp_path, acceptance_spec)

    class Broken(Roles):
        def complete(self, phase, context, evidence_dir, timeout):
            self.phases.append(phase)
            raise HarnessError('reasoning_auth', 'Injected provider authentication failure')

    provider = Broken(acceptance)
    result = supervisor.run_supervisor(directory, provider=provider, device_factory=no_device)
    assert result['status'] == 'ERROR'
    assert provider.phases == ['contract_author']
    assert result['error']['code'] == 'reasoning_auth'
    assert result['model_calls'][0].get('failure_kind') is None


def test_failed_validation_feedback_survives_process_boundary(tmp_path, acceptance_spec, monkeypatch):
    directory, acceptance = create(tmp_path, acceptance_spec)
    checkpoint = supervisor._checkpoint

    class Correcting(Roles):
        def complete(self, phase, context, evidence_dir, timeout):
            answer = deepcopy(super().complete(phase, context, evidence_dir, timeout))
            if phase == 'contract_author' and self.phases.count(phase) == 1:
                answer['acceptance']['contract']['responsiveness']['assertions'] = [0, 1]
            elif phase == 'contract_author':
                assert context['validation_feedback']['candidate']['acceptance']['contract']['responsiveness']['assertions'] == [0, 1]
                assert context['validation_feedback']['validation_error']['code'] == 'ValueError'
                assert context['baseline']['case']['assertions'][0]['expected'][0]['value'] == 255
            return answer

    def die_after_invalid_saved(store, state, phase, error=None):
        checkpoint(store, state, phase, error)
        if phase == 'MODEL_ERROR':
            raise SystemExit('simulated abrupt death after invalid response and validation error persisted')

    provider = Correcting(acceptance)
    monkeypatch.setattr(supervisor, '_checkpoint', die_after_invalid_saved)
    with pytest.raises(SystemExit):
        supervisor.run_supervisor(directory, provider=provider, device_factory=no_device)
    monkeypatch.setattr(supervisor, '_checkpoint', checkpoint)
    resumed = supervisor.resume_supervisor(directory, provider=provider, device_factory=IndependentDevice().factory)
    assert resumed['status'] == 'PASS'
    assert len(resumed['model_calls']) == 4
    assert resumed['model_calls'][0]['state'] == 'ERROR'
    assert resumed['model_calls'][0]['failure_kind'] == 'validation'
