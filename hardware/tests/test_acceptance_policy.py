"""Integration ordering and persistence checks for the required policy."""
from copy import deepcopy
import json

from test_policy_independent import IndependentDevice, acceptance_spec
from flipper_hardware.verification import verify


def test_required_verdict_is_only_finalized_after_transport_release(tmp_path, acceptance_spec):
    source = tmp_path / 'spec.json'
    source.write_text(json.dumps(acceptance_spec))
    device = IndependentDevice()
    checkpoints = []

    def observe(event, report):
        checkpoints.append((event, deepcopy(report), list(device.events)))

    report = verify(source, tmp_path / 'evidence', device_factory=device.factory, observer=observe)
    assert report['acceptance_verdict'] == 'PASS'
    assert checkpoints[-1][0] == 'acceptance_finished'
    assert checkpoints[-1][2][-1] == 'release'
    assert checkpoints[-1][1]['connection']['after'] == 'released'
    assert all(item['acceptance']['verdict'] == 'INCOMPLETE' for _, item, _ in checkpoints[:-1])
    assert device.events.index('uninstall') < len(device.events) - 2
    assert device.events[-2:] == ['probe', 'release']


def test_wrong_hardware_target_never_installs(tmp_path, acceptance_spec):
    class WrongTarget(IndependentDevice):
        def probe(self):
            result = super().probe()
            result['identity']['hardware.target'] = '9'
            return result

    source = tmp_path / 'spec.json'
    source.write_text(json.dumps(acceptance_spec))
    device = WrongTarget()
    report = verify(source, tmp_path / 'evidence', device_factory=device.factory)
    assert report['status'] == 'ERROR'
    assert 'install' not in device.events
    assert len(report['acceptance']['checks']) == 8
    assert report['acceptance_verdict'] != 'PASS'


def test_acceptance_journal_failure_cannot_leave_passed_report(tmp_path, acceptance_spec):
    source = tmp_path / 'spec.json'
    source.write_text(json.dumps(acceptance_spec))
    device = IndependentDevice()

    def observe(event, report):
        if event == 'acceptance_finished':
            raise OSError('journal unavailable')

    evidence = tmp_path / 'evidence'
    report = verify(source, evidence, device_factory=device.factory, observer=observe)
    assert report['test_verdict'] == 'PASS'
    assert report['status'] == report['acceptance_verdict'] == 'ERROR'
    saved = json.loads((evidence / 'report.json').read_text())
    assert saved['acceptance']['verdict'] == 'ERROR'
    assert saved['connection']['after'] == 'released'


def test_policy_catalog_cli_is_offline(capsys):
    from flipper_hardware.cli import main
    assert main(['policies']) == 0
    result = json.loads(capsys.readouterr().out)
    assert 'interactive_app_v1' in json.dumps(result)
    assert 'controlled_exit' in json.dumps(result)


def test_release_exception_without_receipt_cannot_pass(tmp_path, acceptance_spec):
    class FailedRelease(IndependentDevice):
        def __exit__(self, *exc):
            raise OSError('transport did not release')

    source = tmp_path / 'spec.json'
    source.write_text(json.dumps(acceptance_spec))
    device = FailedRelease()
    report = verify(source, tmp_path / 'evidence', device_factory=device.factory)
    assert report['test_verdict'] == 'PASS'
    assert report['acceptance_verdict'] != 'PASS'
    assert report['connection']['after'] == 'claimed'
