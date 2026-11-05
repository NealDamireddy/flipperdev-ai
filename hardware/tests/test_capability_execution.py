import json
from pathlib import Path

import pytest
from PIL import Image

from flipper_hardware.errors import HarnessError
from flipper_hardware.runner import _parse_case, execute_steps


def case(role='expectation', samples=2):
    return {'version': 3, 'name': 'observe', 'steps': [{'id': 'state', 'action': 'observe_state', 'args': {
        'state_id': 'ready', 'pixels': [{'x': 1, 'y': 1, 'value': 255}],
        'timeout_seconds': 1, 'poll_interval_seconds': .5, 'max_samples': samples, 'role': role}}],
        'assertions': [{'step': 'state', 'check': 'state_matches', 'expected': True}]}


class Device:
    def __init__(self, values):
        self.values = iter(values)
        self.guards = 0

    def guard_observation(self):
        self.guards += 1

    def screenshot(self, path):
        Image.new('RGB', (128, 64), next(self.values)).save(path)
        return {'status': 'ok'}


def run(tmp_path, device, spec):
    parsed = _parse_case(json.dumps(spec).encode(), tmp_path)
    report = {}
    execute_steps(parsed, device, tmp_path, tmp_path, report)
    return report


def test_poll_retains_all_frames(tmp_path):
    device = Device(['black', 'white'])
    report = run(tmp_path, device, case())
    assert report['assertions'][0]['status'] == 'PASS'
    assert len(list(tmp_path.rglob('*.png'))) == 2
    assert device.guards == 4


def test_expectation_mismatch_is_fail(tmp_path):
    report = run(tmp_path, Device(['black']), case(samples=1))
    assert report['steps'][0]['status'] == 'OK'
    assert report['assertions'][0]['status'] == 'FAIL'


def test_precondition_stops_before_following_input(tmp_path):
    spec = case('precondition', 1)
    spec['steps'].append({'id': 'input', 'action': 'press', 'args': {'key': 'ok', 'kind': 'short'}})
    with pytest.raises(HarnessError, match='Navigation precondition'):
        run(tmp_path, Device(['black']), spec)
    assert (tmp_path / 'observations/state/samples.json').is_file()


def test_capture_error_retained(tmp_path):
    with pytest.raises(StopIteration):
        run(tmp_path, Device([]), case())
    samples = json.loads((tmp_path / 'observations/state/samples.json').read_text())['samples']
    assert samples[0]['status'] == 'ERROR'


def test_aggregate_samples_rejected(tmp_path):
    spec = case(samples=20)
    spec['steps'] *= 7
    spec['steps'] = [{**s, 'id': f's{i}'} for i, s in enumerate(spec['steps'])]
    with pytest.raises(ValueError, match='120 samples'):
        _parse_case(json.dumps(spec).encode(), tmp_path)
