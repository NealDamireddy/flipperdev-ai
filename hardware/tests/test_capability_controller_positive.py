"""Full standalone controller path using scripted reasoning and simulated hardware."""
import hashlib
import json

from PIL import Image

from flipper_hardware import controller
from test_capability_controller import create
from test_jobs import PinnedDevice
from test_verification import ok, sha, spec


class CounterDevice(PinnedDevice):
    def factory(self, port, directory, *, timeout, fixture_roots):
        assert fixture_roots == []
        self.directory = directory
        return self

    def install(self, artifact, remote):
        self.calls.append('install')
        self.remote[remote] = data = artifact.read_bytes()
        return ok(verified=True, remote_path=remote, sha256=sha(data), application='HW Verify Counter',
                  remote_md5=hashlib.md5(data, usedforsecurity=False).hexdigest())

    def launch(self, remote):
        self.app = 'HW Verify Counter'
        self.value = 0
        return ok(remote_path=remote, application=self.app, installed_this_session=True,
                  remote_md5=hashlib.md5(self.remote[remote], usedforsecurity=False).hexdigest())

    def press(self, key, kind='short'):
        assert self.app == 'HW Verify Counter'
        self.calls.append(key)
        if key == 'ok':
            self.value += 1
        elif key == 'back':
            self.app = None
        return ok()

    def screenshot(self, path):
        image = Image.new('RGB', (128, 64), 'white')
        image.putpixel((9, 40), (0, 0, 0) if self.value else (255, 255, 255))
        image.save(path)
        return ok()

    def command(self, name):
        if name in ('loader info', 'loader_info'):
            return ok(parsed={'application': self.app}, output='No application is running' if self.app is None else self.app)
        return super().command(name)


class Provider:
    def __init__(self): self.calls = []

    def complete(self, phase, context, evidence_dir, timeout):
        self.calls.append(phase)
        if phase == 'navigation':
            return {'rationale': 'Fill only the missing increment route', 'routes': [
                {'id': 'increment', 'actions': [{'key': 'ok', 'kind': 'short'}]}], 'ambiguities': []}
        return {'summary': 'Required assertions passed', 'findings': [
            {'observation': 'Recorded ready state matched', 'evidence': ['assertion-001']}], 'next_action': 'stop'}


def test_controller_compiles_runs_and_cleans_with_frozen_app(tmp_path, spec):
    directory, _ = create(tmp_path, spec)
    device, provider = CounterDevice(), Provider()
    result = controller.run_controller(directory, provider=provider, device_factory=device.factory)
    assert result['controller_state'] == 'PASS', result
    assert result['status'] == result['test_verdict'] == 'PASS'
    assert provider.calls == ['navigation', 'analysis']
    assert not device.remote and device.app is None
    frozen = json.loads((directory / 'job/spec.json').read_text())
    assert frozen['app'] == frozen['capabilities']['contract']['app']
    reports = list((directory / 'job/attempts').rglob('report.json'))
    assert len(reports) == 1
    report = json.loads(reports[0].read_text())
    assert report['capability_summary']['complete']
    assert report['capability_summary']['cleanup'] == 'CLEAN'
    assert len(report['capabilities']) == 4
    assert all(check['behavior'] == 'PASS' for check in report['capabilities'])
    assert controller.resume_controller(directory, provider=provider, device_factory=device.factory) == result
    assert device.calls.count('install') == 1
