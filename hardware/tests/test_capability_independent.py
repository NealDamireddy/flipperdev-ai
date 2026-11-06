"""Independent adversarial checks: all device interactions are in-memory doubles."""
import json
from pathlib import Path

import pytest
from PIL import Image

from flipper_hardware import runner
from flipper_hardware.errors import HarnessError


def observation(role='expectation', samples=1):
    return {'id': 'observe', 'action': 'observe_state', 'args': {
        'state_id': 'accepted', 'pixels': [{'x': 12, 'y': 13, 'value': 255}],
        'timeout_seconds': 1, 'poll_interval_seconds': .5,
        'max_samples': samples, 'role': role}}


class Screen:
    def __init__(self, value=0, lose_owner=False):
        self.value = value
        self.lose_owner = lose_owner
        self.guards = 0
        self.inputs = []

    def guard_observation(self):
        self.guards += 1
        if self.lose_owner and self.guards == 2:
            raise HarnessError('observation_ownership', 'app changed during capture')

    def screenshot(self, path):
        image = Image.new('L', (128, 64), self.value)
        image.save(path)
        return {'status': 'ok', 'matched': True}  # forged advisory field

    def press(self, key, kind):
        self.inputs.append(key)
        return {'status': 'ok'}


def execute(tmp_path, screen, role='expectation'):
    case = {'version': 3, 'name': 'adversarial observation', 'steps': [
        observation(role), {'id': 'later', 'action': 'press', 'args': {'key': 'ok', 'kind': 'short'}}],
        'assertions': [{'step': 'observe', 'check': 'state_matches', 'expected': True}]}
    case = runner._parse_case(json.dumps(case).encode(), tmp_path)
    report = {}
    runner.execute_steps(case, screen, tmp_path, tmp_path, report)
    return report


def test_valid_contradiction_is_fail_and_stops_inputs(tmp_path):
    device = Screen()
    report = execute(tmp_path, device)
    assert report['assertions'][0]['status'] == 'FAIL'
    assert not device.inputs


def test_navigation_mismatch_is_precondition_error_not_product_fail(tmp_path):
    device = Screen()
    with pytest.raises(HarnessError, match='Navigation precondition') as exc:
        execute(tmp_path, device, 'precondition')
    assert exc.value.code == 'navigation_precondition'
    assert not device.inputs
    receipt = json.loads((tmp_path / 'observations/observe/samples.json').read_text())
    assert receipt['samples'][0]['matched'] is False


def test_owner_change_during_capture_cannot_pass(tmp_path):
    device = Screen(255, lose_owner=True)
    with pytest.raises(HarnessError) as exc:
        execute(tmp_path, device)
    assert exc.value.code == 'observation_ownership'
    assert not device.inputs


def test_changed_artifact_cannot_retain_pass(tmp_path):
    report = execute(tmp_path, Screen(255))
    entry = report['steps'][0]
    artifact = tmp_path / entry['result']['samples'][0]['artifact']['path']
    Image.new('L', (128, 64), 0).save(artifact)
    with pytest.raises(ValueError, match='changed'):
        runner._assertion_observation(report['assertions'][0], entry, tmp_path)


def test_late_matching_frame_does_not_pass(tmp_path, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(runner.time, 'monotonic', lambda: now[0])
    class SlowScreen(Screen):
        def screenshot(self, path):
            result = super().screenshot(path)
            now[0] = 2.0
            return result
    with pytest.raises(HarnessError) as exc:
        execute(tmp_path, SlowScreen(255))
    assert exc.value.code == 'observation_deadline'


def test_sample_budget_cannot_expand_per_observation(tmp_path):
    case = {'version': 3, 'name': 'exhaustion', 'steps': [], 'assertions': []}
    for n in range(7):
        step = observation(samples=20)
        step['id'] = f'observe{n}'
        case['steps'].append(step)
    with pytest.raises(ValueError, match='120 samples'):
        runner._parse_case(json.dumps(case).encode(), tmp_path)


def contract_sample(settings=False):
    name = 'synthetic-settings.contract.json' if settings else 'counter.contract.json'
    return json.loads((Path(__file__).resolve().parents[1] / 'contracts' / name).read_text())


def test_unknown_expectation_blocks_instead_of_becoming_optional():
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample()
    contract['requirements'][0]['status'] = 'needs_input'
    with pytest.raises(HarnessError) as exc:
        validate_contract(contract)
    assert exc.value.code == 'blocked_expectation'


def test_source_mechanics_alone_cannot_approve_expected_behavior():
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample()
    contract['requirements'][0]['source'] = 'source_candidate'
    with pytest.raises(HarnessError) as exc:
        validate_contract(contract)
    assert exc.value.code == 'blocked_expectation'


def test_required_profile_requirement_cannot_be_removed():
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample()
    contract['requirements'].pop()
    with pytest.raises(ValueError, match='required'):
        validate_contract(contract)


def test_renamed_setting_states_cannot_share_an_oracle():
    from copy import deepcopy
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample(True)
    a, b = (contract['settings']['states'][key] for key in ('a', 'b'))
    contract['states'][b]['pixels'] = deepcopy(contract['states'][a]['pixels'])
    with pytest.raises(ValueError, match='distinguishable'):
        validate_contract(contract)


def test_boolean_alias_cannot_be_an_integer_test_value():
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample(True)
    contract['settings']['a'] = True
    with pytest.raises(ValueError):
        validate_contract(contract)


def test_wait_only_route_cannot_claim_save():
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample(True)
    for route in contract['routes']:
        if route['id'] == contract['settings']['commit']:
            route['actions'] = [{'wait_seconds': 0}]
    with pytest.raises(ValueError):
        validate_contract(contract)


def test_unknown_discard_is_not_treated_as_unsupported():
    from flipper_hardware.capability_contract import validate_contract
    contract = contract_sample(True)
    contract['settings']['discard_supported'] = None
    with pytest.raises(ValueError):
        validate_contract(contract)


@pytest.mark.parametrize('tamper', ['check', 'step', 'assertion', 'contract'])
def test_compiled_plan_cannot_be_partially_rewritten(tamper):
    from flipper_hardware.capability_compile import compile_contract
    from flipper_hardware.capabilities import validate_contract
    compiled = compile_contract(contract_sample())
    if tamper == 'check':
        compiled['capabilities']['checks'].pop()
    elif tamper == 'step':
        compiled['case']['steps'].pop()
    elif tamper == 'assertion':
        compiled['case']['assertions'].pop()
    else:
        compiled['capabilities']['contract']['requirements'][0]['statement'] = 'different requirement'
    with pytest.raises(ValueError):
        validate_contract(compiled['capabilities'], compiled['case'], compiled['cleanup'])


@pytest.mark.parametrize('mutation', ['missing', 'duplicate'])
def test_receipt_set_must_be_complete_and_unique(mutation):
    from copy import deepcopy
    from flipper_hardware.capability_compile import compile_contract
    from flipper_hardware.capabilities import summarize, summary
    compiled = compile_contract(contract_sample())
    report = {'steps': [{**s, 'status': 'OK'} for s in compiled['case']['steps']],
              'assertions': [{**a, 'status': 'PASS'} for a in compiled['case']['assertions']],
              'connection': {'after': 'released'}, 'test_verdict': 'PASS'}
    if mutation == 'missing':
        report['assertions'].pop()
    else:
        report['steps'].append(deepcopy(report['steps'][0]))
    checks = summarize(compiled['capabilities'], compiled['case'], compiled['cleanup'], report)
    assert not summary(compiled['capabilities'], checks, report)['complete']


def test_cleanup_failure_prevents_complete_acceptance():
    from flipper_hardware.capabilities import summary
    result = summary({'version': 2}, [{'id': 'x', 'behavior': 'PASS'}], {
        'test_verdict': 'PASS', 'connection': {'after': 'released'},
        'cleanup_errors': [{'message': 'owned file remains'}]})
    assert result['behavior'] == 'PASS'
    assert not result['complete']


def make_controller(tmp_path):
    import hashlib
    from flipper_hardware.controller import create_controller
    contract = contract_sample()
    fixture = Path(__file__).parent / 'fixtures/hw_verify_counter.fap'
    (tmp_path / 'fixture.fap').write_bytes(fixture.read_bytes())
    contract['app'] = {'artifact': 'fixture.fap', 'sha256': hashlib.sha256(fixture.read_bytes()).hexdigest(),
                       'remote': contract['app']['remote']}
    (tmp_path / 'contract.json').write_text(json.dumps(contract))
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version': 2, 'objective': 'Check accepted expectations', 'contract': 'contract.json'}))
    directory = tmp_path / 'controller'
    create_controller(objective, directory)
    return directory


class NavigationProposal:
    def __init__(self, response):
        self.response = response
        self.calls = 0

    def complete(self, phase, context, evidence_dir, timeout):
        assert phase == 'navigation'
        self.calls += 1
        return self.response


def never_device(*args, **kwargs):
    raise AssertionError('device access prohibited by independent negative test')


def test_ambiguity_is_durable_and_cannot_resume_into_hardware(tmp_path):
    from flipper_hardware import controller
    directory = make_controller(tmp_path)
    provider = NavigationProposal({'rationale': 'Needs clarification', 'routes': [], 'ambiguities': [
        {'requirement_id': 'interactive.relaunch', 'question': 'Reset or restore?', 'evidence': []}]})
    result = controller.run_controller(directory, provider=provider, device_factory=never_device)
    assert result['controller_state'] == 'BLOCKED_EXPECTATION'
    assert not (directory / 'job').exists()
    again = controller.resume_controller(directory, provider=provider, device_factory=never_device)
    assert again['controller_state'] == 'BLOCKED_EXPECTATION'
    assert provider.calls == 1


def test_controller_detects_frozen_contract_change_before_model_or_hardware(tmp_path):
    from flipper_hardware import controller
    directory = make_controller(tmp_path)
    path = directory / 'contract.json'
    path.chmod(0o600)
    changed = json.loads(path.read_text())
    changed['requirements'][0]['statement'] = 'Agent rewrote expectation'
    path.write_text(json.dumps(changed))
    provider = NavigationProposal({})
    result = controller.run_controller(directory, provider=provider, device_factory=never_device)
    assert result['controller_state'] == 'MODEL_ERROR'
    assert result['error']['code'] == 'controller_input_changed'
    assert provider.calls == 0


def test_controller_rejects_agent_supplied_expected_states(tmp_path):
    from flipper_hardware import controller
    directory = make_controller(tmp_path)
    provider = NavigationProposal({'rationale': 'Change oracle', 'routes': [], 'ambiguities': [], 'states': {}})
    result = controller.run_controller(directory, provider=provider, device_factory=never_device)
    assert result['controller_state'] == 'MODEL_ERROR'
    assert not (directory / 'job').exists()


def test_firmware_mismatch_precedes_any_device_command_or_mutation(tmp_path):
    from flipper_hardware.capability_compile import compile_contract
    from flipper_hardware.verification import verify
    directory = make_controller(tmp_path)
    contract = json.loads((directory / 'contract.json').read_text())
    spec_path = directory / 'compiled.json'
    spec_path.write_text(json.dumps(compile_contract(contract)))
    calls = []
    class MismatchedDevice:
        def __enter__(self):
            calls.append('claim')
            return self
        def __exit__(self, *args):
            calls.append('release')
        def probe(self):
            calls.append('probe')
            return {'status': 'ok', 'identity': {'firmware.origin.fork': 'Official',
                    'firmware.version': '1.5.1-rc', 'firmware.commit.hash': '3c1fa458'}}
        def __getattr__(self, name):
            if name in ('session_events', 'cleanup_errors'):
                return []
            raise AssertionError('Unexpected device access: ' + name)
    result = verify(spec_path, tmp_path / 'verification', device_factory=lambda *a, **kw: MismatchedDevice())
    assert result['error']['code'] == 'firmware_mismatch'
    assert result['test_verdict'] == 'NOT_RUN'
    assert not result['capability_summary']['complete']
    assert calls == ['claim', 'probe', 'release']
