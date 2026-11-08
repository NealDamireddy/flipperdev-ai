"""Recorded observations remain a scoped regression fixture, never a new live run."""
import hashlib
import json
from pathlib import Path


BASELINE = Path(__file__).resolve().parents[1] / 'evidence/integrated_counter_20261107'


def test_retained_live_evidence_is_unchanged():
    summary = json.loads((BASELINE / 'summary.json').read_text())
    for name, expected in summary['copied_files'].items():
        assert hashlib.sha256((BASELINE / name).read_bytes()).hexdigest() == expected, name


def test_observed_hardware_pass_does_not_claim_full_request_compliance():
    summary = json.loads((BASELINE / 'summary.json').read_text())
    status = json.loads((BASELINE / 'status.json').read_text())
    report = json.loads((BASELINE / 'hardware-report.json').read_text())
    assert status['hardware_test'] == status['hardware_acceptance'] == 'PASS'
    assert status['full_request_verification'] == 'NOT_ESTABLISHED'
    assert not summary['full_request_verified']
    assert summary['hardware_assertions_passed'] == 16
    assert summary['required_checks_passed'] == 8
    assert report['setup']['install']['sha256'] == status['artifact_sha256']
    assert 'FuriWaitForever' in (BASELINE / 'main.c').read_text()


def test_previous_cloud_shutdown_receipt_is_retained():
    status = json.loads((BASELINE / 'cloud-status.json').read_text())
    assert status['job_state'] == 'JOB_STATE_CANCELLED'
    assert status['state'] == 'stopped'
    assert 2.75 < status['estimated_usd'] < 2.77
