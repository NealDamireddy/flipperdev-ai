"""Device transport loss must remain an operational error, never a source repair."""
import pytest

from flipperdev.harness import integrated
from flipperdev.studio import repair
from flipperdev.studio import verification as verification
from flipperdev.studio.state import read, save
from test_studio_verification import prepared_run


@pytest.mark.parametrize('feedback_enabled', [False, True])
def test_device_connection_loss_persists_error_without_pass_or_source_repair(tmp_path, monkeypatch, feedback_enabled):
    directory, baseline = prepared_run(tmp_path, monkeypatch)
    request = {'baseline_path': str(baseline)}
    if feedback_enabled:
        request['repair_policy'] = {'max_repairs': 2}
    verification.prepare_request(directory, request)
    frozen = integrated.check_handoff(directory / 'verification')
    original_build = (directory / 'result.json').read_bytes()
    original_source = (directory / 'workspace/main.c').read_bytes()
    monkeypatch.setattr(verification, 'check_ready', lambda config: {'ready': True})
    verification.launch_verification(directory, {'confirm_hardware': True})
    calls = []

    def disconnected(cli, evidence, label, *args):
        calls.append(args[0])
        if args[0] == 'supervisor-create':
            return {'supervisor_state': 'READY'}
        assert args[0] == 'supervisor-run'
        # Model the transport/CLI boundary losing its device during execution;
        # keep its actual failure receipt for later operator recovery.
        save(evidence / 'device-loss.json', {'code': 'device_disconnected',
             'artifact_sha256': frozen['artifact_sha256'], 'operation': 'hardware verification'})
        raise OSError('Flipper serial device disconnected during hardware verification')

    real_verify = integrated.verify
    monkeypatch.setattr(verification, 'verify', lambda *a, **kw: real_verify(*a, **{**kw, 'hardware_runner': disconnected}))
    monkeypatch.setattr(repair.RunBudget, 'hardware', lambda self, *a: disconnected(*a))
    monkeypatch.setattr(repair, 'repair_build', lambda *a, **k: pytest.fail('Transport loss must not invoke coding model repair'))
    verification.run(directory)

    status = verification.verification_status(directory)
    assert status['state'] == 'ERROR'
    assert status['overall_pass'] is False
    assert 'device disconnected' in status['error']
    assert calls == ['supervisor-create', 'supervisor-run']
    assert (directory / 'result.json').read_bytes() == original_build
    assert (directory / 'workspace/main.c').read_bytes() == original_source
    assert read(directory / 'status.json')['verified_success']  # retained build-only result
    assert integrated.check_handoff(directory / 'verification') == frozen
    assert read(directory / 'verification/device-loss.json')['artifact_sha256'] == frozen['artifact_sha256']
    assert not (directory / 'verification/repairs').exists()
    if feedback_enabled:
        report = read(directory / 'verification/repair-report.json')
        assert report['state'] == 'ERROR' and report['repair_attempts'] == 0
        assert report['full_request_verification'] == 'NOT_ESTABLISHED'
    # Reopening/duplicate worker execution cannot silently retry device work.
    verification.run(directory)
    assert calls == ['supervisor-create', 'supervisor-run']
    with verification.hardware_execution_lock():
        pass  # transport failure released the physical-device lease
