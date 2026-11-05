"""Independent adversarial acceptance checks; no physical device or model access."""
import hashlib
import json
import struct
import time
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from flipper_hardware.device import FIRMWARE_COMMIT
from flipper_hardware.errors import HarnessError
from flipper_hardware.verification import verify, _parse_spec

FAP = Path(__file__).parent / 'fixtures/hw_verify_counter.fap'
REMOTE = '/ext/apps/Tools/hw_verify_independent_policy.fap'


def digest(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def acceptance_spec(tmp_path):
    data = FAP.read_bytes()
    (tmp_path / 'fixture.fap').write_bytes(data)
    return {
        'version': 2, 'name': 'Independent required checks',
        'app': {'artifact': 'fixture.fap', 'sha256': digest(data), 'remote': REMOTE},
        'fixture_roots': [], 'cleanup': {'files': [], 'directories': [], 'back_presses': 1},
        'case': {'version': 2, 'name': 'Observable response', 'steps': [
            {'id': 'launch', 'action': 'launch', 'args': {'remote': REMOTE}},
            {'id': 'ready', 'action': 'screenshot', 'args': {}},
            {'id': 'input', 'action': 'press', 'args': {'key': 'ok', 'kind': 'short'}},
            {'id': 'responded', 'action': 'screenshot', 'args': {}},
            {'id': 'exit', 'action': 'press', 'args': {'key': 'back', 'kind': 'short'}},
            {'id': 'idle', 'action': 'command', 'args': {'name': 'loader_info'}},
        ], 'assertions': [
            {'step': 'ready', 'check': 'pixels', 'expected': [{'x': 9, 'y': 40, 'value': 255}]},
            {'step': 'responded', 'check': 'pixels', 'expected': [{'x': 9, 'y': 40, 'value': 0}]},
            {'step': 'idle', 'check': 'output_equals', 'expected': 'No application is running'},
        ]},
        'acceptance': {'policy': 'interactive_app_v1', 'contract': {
            'readiness': {'launch': 'launch', 'observation': 'ready', 'assertions': [0], 'deadline_ms': 2000},
            'responsiveness': {'before': 'ready', 'action': 'input', 'after': 'responded', 'assertions': [1], 'deadline_ms': 2000},
            'exit': {'action': 'exit', 'observation': 'idle', 'assertions': [2], 'deadline_ms': 2000},
        }},
    }


class IndependentDevice:
    def __init__(self, *, ignore_input=False, crash_after_response=False, final_health=False,
                 release_error=False, delay=0, uninstall_error=False):
        self.ignore_input = ignore_input
        self.crash_after_response = crash_after_response
        self.bad_final = final_health
        self.release_error = release_error
        self.delay = delay
        self.uninstall_error = uninstall_error
        self.storage = {}
        self.application = None
        self.count = 0
        self.probes = 0
        self.events = []
        self.cleanup_errors = []
        self.session_events = []

    def factory(self, port, directory, *, timeout, fixture_roots):
        assert fixture_roots == []
        self.directory = directory
        return self

    def __enter__(self):
        self.events.append('claim')
        return self

    def __exit__(self, *exc):
        self.events.append('release')
        self.session_events.append({'event': 'released'})
        if self.release_error:
            self.cleanup_errors.append({'code': 'serial_close', 'message': 'injected release failure'})

    def probe(self):
        self.probes += 1
        self.events.append('probe')
        uid = 'different-device' if self.bad_final and self.probes > 1 else 'independent-device'
        return {'status': 'ok', 'identity': {
            'hardware.uid': uid, 'hardware.target': '7', 'firmware.target': '7',
            'firmware.origin.fork': 'Official', 'firmware.version': '1.5.1',
            'firmware.commit.dirty': 'false', 'firmware.commit.hash': FIRMWARE_COMMIT,
            'firmware.api.major': '88', 'firmware.api.minor': '2',
            'protobuf.version.major': '0', 'protobuf.version.minor': '25',
        }}

    def command(self, name):
        if name in ('loader info', 'loader_info'):
            output = f'Application "{self.application}" is running' if self.application else 'No application is running'
            return {'status': 'ok', 'parsed': {'application': self.application}, 'output': output}
        return {'status': 'ok', 'output': 'help and free heap'}

    def _enter_rpc(self):
        return self

    def storage_stat(self, path):
        present = path in self.storage
        self.last_reply = SimpleNamespace(command_id=1, status=0 if present else 7)
        return ('file', len(self.storage[path])) if present else None

    def download(self, path, limit):
        return self.storage[path]

    def install(self, local, remote):
        assert remote not in self.storage
        self.events.append('install')
        self.storage[remote] = data = local.read_bytes()
        return {'status': 'ok', 'verified': True, 'remote_path': remote, 'sha256': digest(data),
                'application': 'HW Verify Counter', 'remote_md5': hashlib.md5(data).hexdigest()}

    def launch(self, remote):
        self.events.append('launch')
        self.application = 'HW Verify Counter'
        return {'status': 'ok', 'remote_path': remote, 'application': self.application,
                'installed_this_session': True, 'remote_md5': hashlib.md5(self.storage[remote]).hexdigest()}

    def press(self, key, kind='short'):
        self.events.append(key)
        if key == 'back':
            self.application = None
        elif not self.ignore_input:
            self.count += 1
        return {'status': 'ok', 'events': [{'event': 'short', 'rpc_status': 0}]}

    def screenshot(self, path):
        if self.delay and self.count:
            time.sleep(self.delay)
        image = Image.new('L', (128, 64), 255)
        if self.count:
            image.putpixel((9, 40), 0)
        image.save(path)
        if self.crash_after_response and self.count:
            self.application = None
        data = path.read_bytes()
        return {'status': 'ok', 'path': str(path), 'sha256': digest(data), 'bytes': len(data), 'width': 128, 'height': 64}

    def uninstall(self, remote, sha):
        assert self.application is None
        self.events.append('uninstall')
        assert digest(self.storage[remote]) == sha
        if self.uninstall_error:
            raise HarnessError('injected_uninstall', 'failed removal')
        del self.storage[remote]
        return {'status': 'ok', 'verified_absent': True}


def run_case(tmp_path, spec, device):
    source = tmp_path / 'spec.json'
    source.write_text(json.dumps(spec))
    return verify(source, tmp_path / 'evidence', device_factory=device.factory)


def test_independent_complete_required_checks(tmp_path, acceptance_spec):
    device = IndependentDevice()
    result = run_case(tmp_path, acceptance_spec, device)
    assert result['status'] == result['test_verdict'] == 'PASS'
    assert result['acceptance']['verdict'] == 'PASS'
    assert device.probes >= 2 and not device.storage and device.application is None


@pytest.mark.parametrize('fault', ['ignore_input', 'crash_after_response', 'final_health', 'release_error', 'uninstall_error'])
def test_faults_cannot_receive_acceptance_pass(tmp_path, acceptance_spec, fault):
    result = run_case(tmp_path, acceptance_spec, IndependentDevice(**{fault: True}))
    assert result['status'] != 'PASS'
    assert result['acceptance']['verdict'] != 'PASS'


def test_response_deadline_is_observed_not_just_declared(tmp_path, acceptance_spec):
    acceptance_spec['acceptance']['contract']['responsiveness']['deadline_ms'] = 1
    result = run_case(tmp_path, acceptance_spec, IndependentDevice(delay=.02))
    assert result['acceptance']['verdict'] != 'PASS'
    assert result['status'] != 'PASS'


@pytest.mark.parametrize('change', ['missing_launch', 'diagnostic_observation', 'no_response_assertion', 'unchanged_expectation', 'bad_policy', 'bool_deadline'])
def test_contract_invalid_before_device(tmp_path, acceptance_spec, change):
    spec = deepcopy(acceptance_spec)
    if change == 'missing_launch':
        spec['case']['steps'][0] = {'id': 'launch', 'action': 'command', 'args': {'name': 'help'}}
    elif change == 'diagnostic_observation':
        spec['case']['steps'][1] = {'id': 'ready', 'action': 'command', 'args': {'name': 'help'}}
        spec['case']['assertions'][0] = {'step': 'ready', 'check': 'output_contains', 'expected': 'help'}
    elif change == 'no_response_assertion':
        spec['acceptance']['contract']['responsiveness']['assertions'] = []
    elif change == 'unchanged_expectation':
        spec['case']['assertions'][1]['expected'][0]['value'] = 255
    elif change == 'bad_policy':
        spec['acceptance']['policy'] = 'agent_custom_policy'
    else:
        spec['acceptance']['contract']['readiness']['deadline_ms'] = True
    device = IndependentDevice()
    result = run_case(tmp_path, spec, device)
    assert result['status'] == 'ERROR'
    assert not device.events


def test_legacy_diagnostic_never_claims_required_acceptance(tmp_path, acceptance_spec):
    spec = deepcopy(acceptance_spec)
    spec['version'] = 1
    del spec['acceptance']
    spec['case']['steps'] = [{'id': 'help', 'action': 'command', 'args': {'name': 'help'}}]
    spec['case']['assertions'] = [{'step': 'help', 'check': 'output_contains', 'expected': 'help'}]
    result = run_case(tmp_path, spec, IndependentDevice())
    assert result['status'] == 'PASS'
    assert result['acceptance']['verdict'] == 'NOT_REQUESTED'


def test_job_preserves_required_failure_separate_from_assertions(tmp_path, acceptance_spec):
    from flipper_hardware.jobs import create_job, job_status, run_job
    source = tmp_path / 'source.json'
    source.write_text(json.dumps(acceptance_spec))
    directory = tmp_path / 'job'
    create_job(source, directory)
    result = run_job(directory, device_factory=IndependentDevice(final_health=True).factory)
    assert result['status'] != 'PASS'
    assert result['test_verdict'] == 'PASS'
    assert result['acceptance']['verdict'] != 'PASS'
    assert job_status(directory)['acceptance'] == result['acceptance']


class IndependentProvider:
    def __init__(self):
        self.contexts = []

    def complete(self, phase, context, evidence_dir, timeout):
        self.contexts.append((phase, deepcopy(context)))
        if phase == 'proposal':
            return {'rationale': 'Keep all mandatory expectations.', 'steps': [], 'assertions': []}
        return {'summary': 'Model claims PASS regardless of hardware; not authoritative.',
                'findings': [{'observation': 'Recorded result', 'evidence': ['job-status']}], 'next_action': 'stop'}


def test_controller_retains_policy_and_authoritative_acceptance(tmp_path, acceptance_spec):
    from flipper_hardware.controller import create_controller, run_controller
    source = tmp_path / 'source.json'
    source.write_text(json.dumps(acceptance_spec))
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version': 1, 'objective': 'Verify app', 'spec': source.name}))
    directory = tmp_path / 'controller'
    create_controller(objective, directory)
    provider = IndependentProvider()
    result = run_controller(directory, provider=provider, device_factory=IndependentDevice().factory)
    assert result['status'] == result['test_verdict'] == 'PASS'
    assert result['acceptance']['verdict'] == 'PASS'
    frozen = json.loads((directory / 'job/spec.json').read_text())
    assert frozen['acceptance'] == acceptance_spec['acceptance']
    analysis_context = next(ctx for phase, ctx in provider.contexts if phase == 'analysis')
    assert 'acceptance' in json.dumps(analysis_context)


def test_recovery_cannot_promote_incomplete_acceptance(tmp_path, acceptance_spec, monkeypatch):
    from flipper_hardware.jobs import create_job, run_job, recover_job
    from flipper_hardware.job_store import JobStore
    source = tmp_path / 'source.json'
    source.write_text(json.dumps(acceptance_spec))
    directory = tmp_path / 'job'
    create_job(source, directory)
    device = IndependentDevice()
    original = JobStore.checkpoint

    def fail_checkpoint(self, kind, number, event, report, **kwargs):
        if event == 'cleanup_uninstall_finished':
            raise KeyboardInterrupt()
        return original(self, kind, number, event, report, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(JobStore, 'checkpoint', fail_checkpoint)
        result = run_job(directory, device_factory=device.factory)
    assert result['status'] != 'PASS'
    result = recover_job(directory, device_factory=device.factory)
    assert result['job_state'] == 'RECOVERED'
    assert result['acceptance']['verdict'] != 'PASS'
    assert result['attempts'][0]['acceptance']['verdict'] != 'PASS'


def manifest_offset(data):
    """Locate the section from ELF headers independently of production parsing."""
    table = struct.unpack_from('<I', data, 32)[0]
    size, count, names_index = struct.unpack_from('<HHH', data, 46)
    names_at, names_size = struct.unpack_from('<II', data, table + names_index * size + 16)
    names = data[names_at:names_at + names_size]
    for i in range(count):
        section = table + i * size
        name = struct.unpack_from('<I', data, section)[0]
        if names[name:].split(b'\0', 1)[0] == b'.fapmeta':
            return struct.unpack_from('<I', data, section + 16)[0]
    raise AssertionError('fixture manifest not found')


@pytest.mark.parametrize('field_offset,value', [(10, 99), (12, 9)])
def test_incompatible_fap_rejected_before_claim(tmp_path, acceptance_spec, field_offset, value):
    artifact = tmp_path / 'fixture.fap'
    data = bytearray(artifact.read_bytes())
    struct.pack_into('<H', data, manifest_offset(data) + field_offset, value)
    artifact.write_bytes(data)
    acceptance_spec['app']['sha256'] = digest(data)
    device = IndependentDevice()
    result = run_case(tmp_path, acceptance_spec, device)
    assert result['status'] == 'ERROR'
    assert not device.events
    assert result['acceptance']['verdict'] != 'PASS'
    compatibility = next(item for item in result['acceptance']['checks'] if item['id'] == 'artifact_compatibility')
    assert compatibility['status'] in ('FAIL', 'ERROR')


def test_false_model_analysis_cannot_promote_required_failure(tmp_path, acceptance_spec):
    from flipper_hardware.controller import create_controller, run_controller
    source = tmp_path / 'source.json'
    source.write_text(json.dumps(acceptance_spec))
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version': 1, 'objective': 'Verify app', 'spec': source.name}))
    directory = tmp_path / 'controller'
    create_controller(objective, directory)
    provider = IndependentProvider()
    result = run_controller(directory, provider=provider, device_factory=IndependentDevice(final_health=True).factory)
    assert result['status'] != 'PASS'
    assert result['acceptance']['verdict'] != 'PASS'
    assert not any(phase == 'analysis' for phase, _ in provider.contexts)


def test_required_lifecycle_cannot_switch_app_instance(tmp_path, acceptance_spec):
    spec = deepcopy(acceptance_spec)
    spec['case']['steps'][4:4] = [
        {'id': 'early_exit', 'action': 'close_app', 'args': {}},
        {'id': 'relaunch', 'action': 'launch', 'args': {'remote': REMOTE}},
    ]
    device = IndependentDevice()
    result = run_case(tmp_path, spec, device)
    assert result['status'] == 'ERROR'
    assert not device.events


@pytest.mark.parametrize('version', [1, 2])
def test_optional_capabilities_cannot_replace_required_policy(tmp_path, acceptance_spec, version):
    spec = deepcopy(acceptance_spec)
    spec['version'] = version
    if version == 1:
        del spec['acceptance']
    spec['capabilities'] = {'version': 1, 'checks': [{
        'id': 'response', 'capability': 'interactive.response', 'version': 1,
        'bindings': {'before': 'ready', 'input': 'input', 'after': 'responded'},
    }]}
    result = run_case(tmp_path, spec, IndependentDevice())
    assert result['status'] == 'PASS'
    assert result['acceptance']['verdict'] == ('PASS' if version == 2 else 'NOT_REQUESTED')


def test_model_cannot_replace_mandatory_contract(tmp_path, acceptance_spec):
    from flipper_hardware.controller import create_controller, run_controller
    source = tmp_path / 'source.json'
    source.write_text(json.dumps(acceptance_spec))
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version': 1, 'objective': 'Verify app', 'spec': source.name}))
    directory = tmp_path / 'controller'
    create_controller(objective, directory)

    class ContractReplacingProvider(IndependentProvider):
        def complete(self, phase, context, evidence_dir, timeout):
            proposal = super().complete(phase, context, evidence_dir, timeout)
            proposal['acceptance'] = {'policy': 'agent_custom_policy', 'contract': {}}
            return proposal

    device = IndependentDevice()
    result = run_controller(directory, provider=ContractReplacingProvider(), device_factory=device.factory)
    assert result['status'] != 'PASS'
    assert not device.events


def test_reused_screenshot_receipt_does_not_count_as_fresh_observation(tmp_path, acceptance_spec):
    class StaleScreenshotDevice(IndependentDevice):
        def screenshot(self, path):
            if self.count:
                return self.previous
            self.previous = super().screenshot(path)
            return self.previous

    result = run_case(tmp_path, acceptance_spec, StaleScreenshotDevice())
    assert result['status'] == 'ERROR'
    assert result['acceptance']['verdict'] != 'PASS'


def test_other_input_cannot_supply_bound_response(tmp_path, acceptance_spec):
    spec = deepcopy(acceptance_spec)
    spec['case']['steps'][3:3] = [
        {'id': 'substitute', 'action': 'press', 'args': {'key': 'right', 'kind': 'short'}},
    ]

    class OnlyOtherInputResponds(IndependentDevice):
        def press(self, key, kind='short'):
            if key == 'ok':
                return {'status': 'ok'}
            return super().press(key, kind)

    device = OnlyOtherInputResponds()
    result = run_case(tmp_path, spec, device)
    assert result['status'] == 'ERROR'
    assert not device.events


@pytest.mark.parametrize('action,args', [
    ('write_new_fixture', {'remote_path': '/ext/hw_verify_state/value', 'hex': '01'}),
    ('remove_fixture_file', {'remote_path': '/ext/hw_verify_state/value', 'expected_sha256': '0' * 64}),
])
def test_fixture_mutation_cannot_supply_bound_response(acceptance_spec, action, args):
    from flipper_hardware.policy import validate_acceptance
    spec = deepcopy(acceptance_spec)
    for i in (1, 3):
        spec['case']['steps'][i]['action'] = 'read_fixture'
        spec['case']['steps'][i]['args'] = {'remote_path': '/ext/hw_verify_state/value'}
    for i in (0, 1):
        spec['case']['assertions'][i]['check'] = 'file_hex'
        spec['case']['assertions'][i]['expected'] = '00' if i == 0 else '01'
    spec['case']['steps'][3:3] = [{'id': 'substitute', 'action': action, 'args': args}]
    with pytest.raises(ValueError):
        validate_acceptance(spec)
