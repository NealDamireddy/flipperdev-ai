"""Regression checks for the preserved optional capability declarations."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from flipper_hardware.capabilities import catalog, validate_contract, summarize

CASES = Path(__file__).resolve().parents[1] / 'cases'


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
