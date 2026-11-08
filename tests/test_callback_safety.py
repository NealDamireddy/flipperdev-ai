"""Nonblocking callback regression using generated source and the real AST gate."""
from pathlib import Path
import hashlib
from types import SimpleNamespace

import pytest

from flipperdev.harness.resource_diagnostics import analyze_workspace_resources


def report_for(tmp_path, body, signature='InputEvent* event, void* context'):
    (tmp_path / 'main.c').write_text(f'void input({signature}) {{ {body} }}\n')
    return analyze_workspace_resources(tmp_path)


@pytest.mark.parametrize('call', [
    'furi_mutex_acquire(mutex, FuriWaitForever)',
    'furi_mutex_acquire(mutex, 10)',
    'furi_message_queue_put(queue, event, FuriWaitForever)',
    'furi_message_queue_get(queue, event, 1)',
    'furi_semaphore_acquire(semaphore, FuriWaitForever)',
    'furi_delay_ms(1)',
    'furi_thread_join(thread)',
])
def test_input_callback_blocking_calls_prevent_static_certification(tmp_path, call):
    report = report_for(tmp_path, call + ';')
    assert not report.passed_under_assumptions
    assert report.input_callback_check == 'BLOCKED_OR_UNVERIFIED'
    assert any(f.rule_id == 'FZ_CB_001' and call in f.evidence for f in report.findings)


@pytest.mark.parametrize('timeout', ['0', '0U', '0UL', '(0)', '0x00'])
def test_nonblocking_queue_is_allowed_without_claiming_proof(tmp_path, timeout):
    report = report_for(tmp_path, f'furi_message_queue_put(queue, event, {timeout});')
    assert report.passed_under_assumptions
    assert report.input_callback_check == 'NO_KNOWN_BLOCKING_CALLS'
    assert any('not proof of nonblocking' in s for s in report.documented_limitations)


def test_unknown_timeout_is_unverified_and_blocks_certification(tmp_path):
    report = report_for(tmp_path, 'furi_mutex_acquire(mutex, TIMEOUT);')
    assert not report.passed_under_assumptions
    assert 'zero timeout cannot be established' in report.findings[0].evidence


def test_registration_and_cross_file_helper_are_followed(tmp_path):
    (tmp_path / 'main.c').write_text('''
void cb(void* event, void* ctx) { enqueue(event); }
void app(void) { view_port_input_callback_set(vp, cb, ctx); }
''')
    (tmp_path / 'helper.h').write_text('void enqueue(void* ev) { furi_message_queue_put(q, ev, FuriWaitForever); }')
    report = analyze_workspace_resources(tmp_path)
    assert not report.passed_under_assumptions
    finding = next(f for f in report.findings if f.rule_id == 'FZ_CB_001')
    assert finding.function_name == 'enqueue'
    assert finding.source_path == 'helper.h'


def test_unresolved_registered_callback_is_not_certified(tmp_path):
    (tmp_path / 'main.c').write_text('void app(void) { view_set_input_callback(view, callbacks[0]); }')
    report = analyze_workspace_resources(tmp_path)
    assert not report.passed_under_assumptions
    assert report.findings[0].rule_id == 'FZ_CB_002'


def test_comments_and_main_loop_waits_are_not_callback_violations(tmp_path):
    (tmp_path / 'main.c').write_text('''
void input(InputEvent *ev, void *ctx) {
    /* furi_mutex_acquire(m, FuriWaitForever); */
    furi_message_queue_put(q, ev, 0);
}
void app(void) { furi_message_queue_get(q, ev, FuriWaitForever); }
''')
    assert analyze_workspace_resources(tmp_path).passed_under_assumptions


def test_prior_live_counter_observations_preserved_but_new_static_gate_rejects(tmp_path):
    baseline = Path(__file__).resolve().parents[1] / 'evidence/integrated_counter_20261107/main.c'
    (tmp_path / 'main.c').write_bytes(baseline.read_bytes())
    report = analyze_workspace_resources(tmp_path)
    findings = [f for f in report.findings if f.rule_id == 'FZ_CB_001']
    assert len(findings) == 2
    assert {f.function_name for f in findings} == {'counter_input'}
    assert not report.passed_under_assumptions


def test_agent_completion_gate_rejects_compiled_blocking_callback_then_accepts_repair(tmp_path):
    from flipperdev.harness.agent_loop import CodingTaskSpec, evaluate_workspace_verification

    source = tmp_path / 'main.c'
    (tmp_path / 'application.fam').write_text('App(appid="callback", entry_point="app")')
    source.write_text('void input(InputEvent* e, void* c) { furi_message_queue_put(q, e, FuriWaitForever); }')
    executor = SimpleNamespace(
        sandbox=SimpleNamespace(workspace_root=tmp_path),
        snapshot_source_hashes=lambda: {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()},
        last_build_result={'success': True, 'fap_artifacts': [{'sha256': 'a' * 64, 'path': 'app.fap'}]},
    )
    task = CodingTaskSpec(task_id='callback', title='Callback gate', task_kind='repair', user_prompt='Keep input nonblocking')
    failed, _ = evaluate_workspace_verification(task, executor)
    assert failed.build_succeeded
    assert not failed.verified_pass
    assert not failed.resource_diagnostics_passed
    assert any('FZ_CB_001' in note for note in failed.verification_notes)
    source.write_text('void input(InputEvent* e, void* c) { furi_message_queue_put(q, e, 0); }')
    repaired, _ = evaluate_workspace_verification(task, executor)
    assert repaired.verified_pass
    assert repaired.resource_diagnostics_passed
