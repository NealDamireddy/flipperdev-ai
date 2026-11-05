"""Regression checks for compiled profiles and optional capability declarations."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from flipper_hardware.capability_compile import compile_contract
from flipper_hardware.capabilities import catalog, validate_contract, summarize, summary
from flipper_hardware.jobs import create_job
from flipper_hardware.verification import _parse_spec
from test_verification import FAP, sha

CASES = Path(__file__).resolve().parents[1] / 'cases'


def compiled(tmp_path):
    contract = json.loads((Path(__file__).parents[1] / 'contracts/counter.contract.json').read_text())
    (tmp_path / 'input.fap').write_bytes(FAP.read_bytes())
    contract['app'] = {'artifact': 'input.fap', 'sha256': sha(FAP.read_bytes()), 'remote': contract['app']['remote']}
    return compile_contract(contract)


def test_weakened_compilation_rejected(tmp_path):
    spec = compiled(tmp_path)
    spec['case']['assertions'].pop()
    with pytest.raises(ValueError, match='modified'):
        _parse_spec(json.dumps(spec).encode(), tmp_path)


def test_durable_job_rebinds_compiled_artifact(tmp_path):
    spec = compiled(tmp_path)
    source = tmp_path / 'spec.json'
    source.write_text(json.dumps(spec))
    result = create_job(source, tmp_path / 'job')
    assert result['job_state'] == 'READY'
    frozen, _, _ = _parse_spec((tmp_path / 'job/spec.json').read_bytes(), tmp_path / 'job')
    assert frozen['app']['artifact'] == 'app.fap'
    assert frozen['capabilities']['contract']['app'] == frozen['app']
    assert frozen['capabilities']['contract_hash'] != spec['capabilities']['contract_hash']


def test_required_checks_need_all_receipts_and_clean_cleanup(tmp_path):
    spec = compiled(tmp_path)
    report = {'steps': [{**s, 'status': 'OK'} for s in spec['case']['steps']],
              'assertions': [{**s, 'status': 'PASS'} for s in spec['case']['assertions']],
              'connection': {'after': 'released'}, 'test_verdict': 'PASS'}
    checks = summarize(spec['capabilities'], spec['case'], spec['cleanup'], report)
    assert summary(spec['capabilities'], checks, report)['complete']
    report['cleanup_errors'] = [{'code': 'uninstall_failed'}]
    assert not summary(spec['capabilities'], checks, report)['complete']
    report['assertions'].pop()
    checks = summarize(spec['capabilities'], spec['case'], spec['cleanup'], report)
    assert checks[-1]['status'] != 'PASS'


def test_duplicate_receipts_do_not_pass(tmp_path):
    spec = compiled(tmp_path)
    report = {'steps': [{**s, 'status': 'OK'} for s in spec['case']['steps']],
              'assertions': [{**s, 'status': 'PASS'} for s in spec['case']['assertions']]}
    report['steps'].append(deepcopy(report['steps'][0]))
    assert all(c['status'] != 'PASS' for c in summarize(spec['capabilities'], spec['case'], spec['cleanup'], report))


def sample(name='counter'):
    return json.loads((CASES / f'{name}.verify.json').read_text())


@pytest.mark.parametrize('name', ['counter', 'counter-negative', 'pomodoro'])
def test_selected_capability_contracts_are_resolved(name):
    spec = sample(name)
    required = validate_contract(spec['capabilities'], spec['case'], spec['cleanup'])
    assert required
    assert all(r['assertion_indices'] for r in required)


def test_optional_capability_requires_evidence_and_preserves_failed_assertions():
    spec = sample()
    checks = summarize(spec['capabilities'], spec['case'], spec['cleanup'], {})
    assert all(c['status'] == 'NOT_RUN' for c in checks)
    report = {'steps': [{**s, 'status': 'OK'} for s in spec['case']['steps']],
              'assertions': [{**a, 'status': 'PASS'} for a in spec['case']['assertions']]}
    report['assertions'][1]['status'] = 'FAIL'
    checks = summarize(spec['capabilities'], spec['case'], spec['cleanup'], report)
    assert next(c for c in checks if c['capability'] == 'interactive.response')['status'] == 'FAIL'


def test_response_cannot_be_declared_with_unchanged_expected_pixel():
    spec = sample()
    spec['case']['assertions'][1]['expected'][0]['value'] = 255
    with pytest.raises(ValueError, match='expected pixel change'):
        validate_contract(spec['capabilities'], spec['case'], spec['cleanup'])


def test_catalog_cannot_be_mutated_by_its_caller():
    original = deepcopy(catalog())
    catalog()['capabilities'].clear()
    assert catalog() == original
