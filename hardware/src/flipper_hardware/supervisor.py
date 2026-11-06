"""Durable contract author, independent reviewers, and deterministic job supervisor.

Reasoning roles bind and review a frozen plan. They never operate the device or
change its observations, expected values, artifact, or cleanup ownership.
"""

from copy import deepcopy
from pathlib import Path
from sqlite3 import Error as SQLiteError

from . import jobs
from .controller import (
    MAX_REPORT_BYTES, _budgets, _case_budget, _context as frozen_context,
    create_controller,
)
from .controller_store import ControllerStore, decode, digest, json_bytes, read_bytes
from .errors import HarnessError
from .job_store import durable_file, sync_directory
from .runner import MAX_CASE_BYTES, _integer, _number, error_record, stamp
from .supervisor_store import SupervisorStore
from .verification import _parse_spec

ROLES = ('contract_author', 'contract_review', 'evidence_review')
AUTHOR_ATTEMPT_LIMIT = 2
ROLE_CAPACITY = {'contract_author': 3, 'contract_review': 2, 'evidence_review': 1}
ROLE_PHASE = dict(zip(ROLES, ('AUTHORING', 'REVIEWING', 'REVIEWING_EVIDENCE')))
ROLE_READY = dict(zip(ROLES, ('READY', 'AUTHORED', 'EVIDENCE_READY')))
BUSY = set(ROLE_PHASE.values()) | {'CREATING_JOB', 'EXECUTING'}
FINISHED = {'PASS', 'FAIL', 'REJECTED'}
PHASES = BUSY | FINISHED | {'READY', 'AUTHORED', 'APPROVED', 'EVIDENCE_READY', 'MODEL_ERROR', 'NEEDS_OPERATOR'}


def _checked(path, sha, limit):
    raw = read_bytes(path, limit)
    if digest(raw) != sha:
        raise HarnessError('supervisor_input_changed', f'Frozen supervisor file changed: {path.name}')
    return raw


def _once(path, raw):
    if path.exists() or path.is_symlink():
        if read_bytes(path, len(raw)) != raw:
            raise HarnessError('supervisor_input_changed', f'Existing evidence differs: {path.name}')
    else:
        durable_file(path, raw, readonly=True)
        sync_directory(path.parent)


def create_supervisor(objective_path, directory, *, ufbt=None, sdk_dir=None,
                      build_timeout=120, build_factory=None):
    """Freeze objective, source context, app artifact and a v1 test plan without USB."""
    store = SupervisorStore(directory)
    store.directory.mkdir(mode=0o700)
    sync_directory(store.directory.parent)
    with store.lease(exclusive=True, initialize=True):
        create_controller(objective_path, store.directory / 'inputs', ufbt=ufbt,
                          sdk_dir=sdk_dir, build_timeout=build_timeout, build_factory=build_factory)
        input_store = ControllerStore(store.directory / 'inputs')
        frozen = input_store.read()
        context = frozen_context(input_store, frozen)
        if frozen['budgets']['model_calls'] < 3:
            raise ValueError('supervisor needs a budget for at least three independent role calls')
        if context['baseline']['version'] != 1:
            raise ValueError('supervisor authoring requires a version-1 baseline without acceptance')
        raw = read_bytes(input_store.directory / 'controller.json', 2 * 1024 * 1024)
        state = {
            'version': 1, 'created': stamp(), 'phase': 'READY',
            'objective': frozen['objective'], 'budgets': frozen['budgets'],
            'inputs_state_sha256': digest(raw), 'calls': [], 'author': None,
            'contract_review': None, 'approved_spec': None, 'job_binding': None,
            'report': None, 'evidence_review': None, 'error': None,
        }
        store.write(state)
        return _view(store, state, False)


def _state(store):
    state = store.read()
    if state.get('phase') not in PHASES or _budgets(state.get('budgets')) != state['budgets']:
        raise ValueError('invalid supervisor phase or budgets')
    calls = state.get('calls')
    if not isinstance(calls, list) or len(calls) > state['budgets']['model_calls']:
        raise ValueError('invalid supervisor model call journal')
    for i, call in enumerate(calls, 1):
        if (call.get('number') != i or call.get('phase') not in ROLES
                or call.get('state') not in ('STARTED', 'DONE', 'ERROR', 'INTERRUPTED')):
            raise ValueError('invalid supervisor model call')
    return state


def _inputs(store, state):
    input_store = ControllerStore(store.directory / 'inputs')
    raw = _checked(input_store.directory / 'controller.json', state['inputs_state_sha256'], 2 * 1024 * 1024)
    frozen = decode(raw)
    if state['objective'] != frozen['objective'] or state['budgets'] != frozen['budgets']:
        raise HarnessError('supervisor_input_changed', 'Supervisor differs from the frozen objective')
    context = frozen_context(input_store, frozen)
    if context['baseline']['version'] != 1:
        raise ValueError('supervisor baseline is not version 1')
    context['inputs'] = [{'id': key, **value} for key, value in context['inputs'].items()]
    return context


def _call_response(store, state, number, role):
    _integer(number, 1, len(state['calls']), 'model call number')
    call = state['calls'][number - 1]
    if call['phase'] != role or call['state'] != 'DONE':
        raise HarnessError('supervisor_state', 'Accepted role does not name a completed model call')
    return decode(_checked(store.directory / call['response']['path'], call['response']['sha256'], MAX_CASE_BYTES))


def _checkpoint(store, state, phase, error=None):
    state.update(phase=phase, error=error)
    store.write(state)


def _role(store, state, provider, role, context, validator):
    # A completed response can be replayed if the process died before publishing
    # its next phase. Fresh calls always use a new provider invocation/directory.
    prior = [call for call in state['calls'] if call['phase'] == role]
    if prior and prior[-1]['state'] == 'DONE':
        call = prior[-1]
        response = _call_response(store, state, call['number'], role)
        _checked(store.directory / call['context']['path'], call['context']['sha256'], 256 * 1024)
        if digest(json_bytes(context)) != call['context']['sha256']:
            raise HarnessError('supervisor_input_changed', 'Role context changed before replay')
        return call['number'], validator(response)
    if role == 'contract_author' and len(prior) >= AUTHOR_ATTEMPT_LIMIT:
        _checkpoint(store, state, 'MODEL_ERROR', {'code': 'author_attempt_budget_exhausted', 'message': 'Contract author has used its two-call attempt budget'})
        return None
    if state['budgets']['model_calls'] - len(state['calls']) < ROLE_CAPACITY[role]:
        _checkpoint(store, state, 'MODEL_ERROR', {'code': 'model_budget_reserved', 'message': 'Remaining model budget cannot cover this role and mandatory independent review'})
        return None
    if len(state['calls']) >= state['budgets']['model_calls']:
        _checkpoint(store, state, 'MODEL_ERROR', {'code': 'model_budget_exhausted', 'message': 'Supervisor model budget exhausted'})
        return None
    number = len(state['calls']) + 1
    call = {'number': number, 'phase': role, 'state': 'STARTED', 'started': stamp(),
            'evidence_dir': f'model-{number:03d}'}
    state['calls'].append(call)
    _checkpoint(store, state, ROLE_PHASE[role])
    validation_started = False
    try:
        raw_context = json_bytes(context)
        if len(raw_context) > 256 * 1024:
            raise ValueError('supervisor role context exceeds size limit')
        name = f'model-{number:03d}.context.json'
        _once(store.directory / name, raw_context)
        call['context'] = {'path': name, 'sha256': digest(raw_context)}
        store.write(state)
        response = provider.complete(role, deepcopy(context), store.directory / call['evidence_dir'],
                                     state['budgets']['model_timeout'])
        raw_response = json_bytes(response)
        if len(raw_response) > MAX_CASE_BYTES:
            raise ValueError('supervisor model response exceeds size limit')
        name = f'model-{number:03d}.response.json'
        _once(store.directory / name, raw_response)
        call['response'] = {'path': name, 'sha256': digest(raw_response)}
        store.write(state)
        validation_started = True
        value = validator(response)
        call.update(state='DONE', finished=stamp())
        store.write(state)
        return number, value
    except (Exception, KeyboardInterrupt) as exc:
        error = ({'code': 'cancelled', 'message': 'Supervisor model call interrupted'}
                 if isinstance(exc, KeyboardInterrupt) else error_record(exc))
        if validation_started and isinstance(exc, (ValueError, HarnessError)):
            call['failure_kind'] = 'validation'
            call['validation_error'] = error
        call.update(state='INTERRUPTED' if isinstance(exc, KeyboardInterrupt) else 'ERROR', finished=stamp(), error=error)
        _checkpoint(store, state, 'MODEL_ERROR', error)
        return None


def _author_request(store, state, context):
    from .contract_agents import author_context

    request = author_context(context['baseline'], context['objective'], context['inputs'])
    failed = [call for call in state['calls'] if call['phase'] == 'contract_author'
              and call.get('failure_kind') == 'validation']
    if failed:
        call = failed[-1]
        response = call['response']
        candidate = decode(_checked(store.directory / response['path'], response['sha256'], MAX_CASE_BYTES))
        request['validation_feedback'] = {
            'attempt': call['number'], 'candidate': candidate,
            'validation_error': deepcopy(call['validation_error']),
            'instruction': 'Correct only acceptance bindings and deadlines; preserve the frozen baseline.',
        }
    return request


def _authored(store, state, context):
    from .contract_agents import validate_authored_contract

    if state['author'] is None:
        raise HarnessError('supervisor_state', 'Missing completed contract author')
    response = _call_response(store, state, state['author'], 'contract_author')
    spec = validate_authored_contract(response, context['baseline'], store.directory / 'inputs')
    _case_budget(spec, state['budgets'])
    return spec


def _reviewed(store, state, context, spec):
    from .contract_agents import review_context, validate_contract_review

    if state['contract_review'] is None:
        raise HarnessError('supervisor_state', 'Missing independent contract review')
    request = review_context(spec, context['objective'], context['inputs'])
    response = _call_response(store, state, state['contract_review'], 'contract_review')
    review = validate_contract_review(response, request)
    if review['decision'] != 'APPROVE':
        raise HarnessError('supervisor_contract_rejected', 'Independent reviewer rejected the contract')


def _approved(store, state, context):
    spec = _authored(store, state, context)
    _reviewed(store, state, context, spec)
    approved = state['approved_spec']
    if approved is None or approved['path'] != 'inputs/approved-spec.json':
        raise HarnessError('supervisor_state', 'Missing frozen approved specification')
    raw = _checked(store.directory / approved['path'], approved['sha256'], MAX_CASE_BYTES)
    if raw != json_bytes(spec):
        raise HarnessError('supervisor_input_changed', 'Approved specification differs from author and review')
    _parse_spec(raw, store.directory / 'inputs')
    return spec


def _binding(job):
    return {'created': job['manifest']['created'], 'spec_sha256': job['manifest']['spec']['sha256'],
            'artifact_sha256': job['manifest']['artifact']['sha256']}


def _job(store, state, context):
    path = store.directory / 'job'
    if not path.exists() and not path.is_symlink():
        if state['job_binding'] is not None or state['phase'] in {'EXECUTING', 'EVIDENCE_READY', 'REVIEWING_EVIDENCE', 'PASS', 'FAIL'}:
            raise HarnessError('supervisor_job_missing', 'Supervisor durable job is missing')
        return None
    if path.is_symlink():
        raise HarnessError('supervisor_job_mismatch', 'Durable job must not be a symlink')
    spec = _approved(store, state, context)
    job = jobs.job_status(path)
    manifest = job['manifest']
    if state['job_binding'] is not None and _binding(job) != state['job_binding']:
        raise HarnessError('supervisor_job_mismatch', 'Durable job binding changed')
    if (manifest['source_spec']['sha256'] != state['approved_spec']['sha256']
            or manifest['artifact']['sha256'] != spec['app']['sha256']
            or manifest['max_attempts'] != state['budgets']['max_attempts']
            or manifest['max_recoveries'] != state['budgets']['max_recoveries']):
        raise HarnessError('supervisor_job_mismatch', 'Durable job differs from the approved specification')
    raw = _checked(path / jobs.SPEC, manifest['spec']['sha256'], MAX_CASE_BYTES)
    actual = decode(raw)
    if json_bytes(actual) != json_bytes(spec):
        # Job freezing may reorder app keys. Canonicalize without allowing bool/int equality.
        import json
        if json.dumps(actual, sort_keys=True) != json.dumps(spec, sort_keys=True):
            raise HarnessError('supervisor_job_mismatch', 'Frozen job case differs from approved specification')
    _checked(path / jobs.ARTIFACT, manifest['artifact']['sha256'], 8 * 1024 * 1024)
    return job


def _report(store, state, job):
    if not job['attempts']:
        raise HarnessError('supervisor_report', 'Completed job has no attempt evidence')
    number = job['attempts'][-1]['number']
    _integer(number, 1, state['budgets']['max_attempts'], 'attempt number')
    path = f'job/attempts/{number:04d}/report.json'
    raw = read_bytes(store.directory / path, MAX_REPORT_BYTES)
    if state['report'] is None:
        state['report'] = {'path': path, 'sha256': digest(raw)}
        store.write(state)
    elif state['report'] != {'path': path, 'sha256': digest(raw)}:
        raise HarnessError('supervisor_input_changed', 'Final hardware report changed')
    report = decode(raw)
    if report.get('status') != job['job_state'] or report.get('acceptance_verdict') != job['acceptance_verdict']:
        raise HarnessError('supervisor_report', 'Final report differs from durable job verdict')
    return report


def _view(store, state, active):
    visible = 'INTERRUPTED' if state['phase'] in BUSY and not active else state['phase']
    job = None
    error = state['error']
    try:
        context = _inputs(store, state)
        job = _job(store, state, context)
        if state['phase'] in {'PASS', 'FAIL'}:
            if job is None or state['evidence_review'] is None:
                raise HarnessError('supervisor_state', 'Finished supervisor lacks independent evidence review')
            from .contract_agents import evidence_context, validate_evidence_review
            report = _report(store, state, job)
            reviewed = validate_evidence_review(
                _call_response(store, state, state['evidence_review'], 'evidence_review'), evidence_context(_approved(store, state, context), report))
            if state['phase'] == 'PASS' and (job['job_state'] != 'PASS' or job['acceptance_verdict'] != 'PASS' or reviewed['decision'] != 'APPROVE'):
                raise HarnessError('supervisor_state', 'PASS lacks authoritative acceptance and review')
            if state['phase'] == 'FAIL' and job['job_state'] != 'FAIL':
                raise HarnessError('supervisor_state', 'FAIL differs from the durable job')
    except (OSError, ValueError, KeyError, HarnessError, SQLiteError) as exc:
        visible, error = 'NEEDS_OPERATOR', error_record(exc)
    status = visible if visible in {'PASS', 'FAIL'} else ('OK' if visible in {'READY', 'AUTHORED', 'APPROVED', 'EVIDENCE_READY'} else 'ERROR')
    return {
        'status': status, 'supervisor_state': visible, 'persisted_state': state['phase'], 'active': active,
        'supervisor_dir': str(store.directory), 'objective': state['objective'],
        'budgets': state['budgets'], 'remaining_model_calls': state['budgets']['model_calls'] - len(state['calls']),
        'model_calls': state['calls'], 'author': state['author'], 'contract_review': state['contract_review'],
        'approved_spec': state['approved_spec'], 'job_binding': state['job_binding'], 'job': job,
        'test_verdict': job['test_verdict'] if job else 'NOT_RUN',
        'acceptance': job.get('acceptance') if job else None,
        'acceptance_verdict': job.get('acceptance_verdict', 'NOT_RUN') if job else 'NOT_RUN',
        'evidence_review': state['evidence_review'], 'error': error,
    }


def supervisor_status(directory):
    store = SupervisorStore(directory)
    with store.lease(exclusive=False) as unlocked:
        return _view(store, _state(store), not unlocked)


def _continue(store, state, provider, *, resume, port, timeout, device_factory):
    from .contract_agents import (
        author_context, validate_authored_contract, review_context,
        validate_contract_review, evidence_context, validate_evidence_review,
    )

    context = _inputs(store, state)
    if state['phase'] in FINISHED:
        return _view(store, state, False)
    if state['phase'] in BUSY | {'MODEL_ERROR', 'NEEDS_OPERATOR'}:
        if not resume:
            return {**_view(store, state, False), 'status': 'ERROR',
                    'error': {'code': 'supervisor_resume_required', 'message': 'Use supervisor-resume to continue interrupted work'}}
        for call in state['calls']:
            if call['state'] == 'STARTED':
                call.update(state='INTERRUPTED', finished=stamp(), error={'code': 'interrupted', 'message': 'Previous model process lost ownership'})
        phase = state['phase']
        if phase in ROLE_PHASE.values() or phase == 'MODEL_ERROR':
            if not state['calls']:
                raise ValueError('model phase has no reserved call')
            phase = ROLE_READY[state['calls'][-1]['phase']]
        elif state['approved_spec'] is not None:
            phase = 'CREATING_JOB' if state['job_binding'] is None else 'EXECUTING'
        elif state['author'] is not None:
            phase = 'AUTHORED'
        else:
            phase = 'READY'
        _checkpoint(store, state, phase)
    while True:
        phase = state['phase']
        if phase == 'READY':
            result = _role(store, state, provider, 'contract_author',
                           _author_request(store, state, context),
                           lambda value: validate_authored_contract(value, context['baseline'], store.directory / 'inputs'))
            if result is None:
                author_calls = [call for call in state['calls'] if call['phase'] == 'contract_author']
                if author_calls and author_calls[-1].get('failure_kind') == 'validation':
                    if len(author_calls) >= AUTHOR_ATTEMPT_LIMIT:
                        _checkpoint(store, state, 'MODEL_ERROR', {'code': 'author_attempt_budget_exhausted', 'message': 'Contract author has used its two-call attempt budget'})
                    elif state['budgets']['model_calls'] - len(state['calls']) < ROLE_CAPACITY['contract_author']:
                        _checkpoint(store, state, 'MODEL_ERROR', {'code': 'model_budget_reserved', 'message': 'Remaining model budget cannot cover author correction and mandatory independent review'})
                    else:
                        _checkpoint(store, state, 'READY')
                        continue
                break
            state['author'] = result[0]
            _case_budget(result[1], state['budgets'])
            _checkpoint(store, state, 'AUTHORED')
        elif phase == 'AUTHORED':
            spec = _authored(store, state, context)
            request = review_context(spec, context['objective'], context['inputs'])
            result = _role(store, state, provider, 'contract_review', request,
                           lambda value: validate_contract_review(value, request))
            if result is None:
                break
            state['contract_review'] = result[0]
            if result[1]['decision'] != 'APPROVE':
                _checkpoint(store, state, 'REJECTED', {'code': 'contract_rejected', 'message': 'Independent reviewer rejected the contract before USB use'})
                break
            raw = json_bytes(spec)
            _once(store.directory / 'inputs' / 'approved-spec.json', raw)
            state['approved_spec'] = {'path': 'inputs/approved-spec.json', 'sha256': digest(raw)}
            _checkpoint(store, state, 'APPROVED')
        elif phase in {'APPROVED', 'CREATING_JOB'}:
            if state['budgets']['model_calls'] - len(state['calls']) < 1:
                _checkpoint(store, state, 'MODEL_ERROR', {'code': 'model_budget_reserved', 'message': 'Hardware execution requires reserved evidence review capacity'})
                break
            _approved(store, state, context)
            _checkpoint(store, state, 'CREATING_JOB')
            job = _job(store, state, context)
            if job is None:
                job = jobs.create_job(store.directory / state['approved_spec']['path'], store.directory / 'job',
                                      max_attempts=state['budgets']['max_attempts'], max_recoveries=state['budgets']['max_recoveries'])
                job = _job(store, state, context)
            state['job_binding'] = _binding(job)
            _checkpoint(store, state, 'EXECUTING')
        elif phase == 'EXECUTING':
            job = _job(store, state, context)
            if job['active']:
                raise HarnessError('supervisor_job_busy', 'Another process owns this supervisor job')
            if job['job_state'] not in jobs.TERMINAL:
                action = jobs.run_job if job['job_state'] in {'READY', 'RECOVERED'} else jobs.resume_job
                job = action(store.directory / 'job', port=port, timeout=timeout, device_factory=device_factory)
                job = _job(store, state, context)
            if job['job_state'] not in {'PASS', 'FAIL'}:
                _checkpoint(store, state, 'NEEDS_OPERATOR', job.get('error') or {'code': 'supervisor_job_incomplete', 'message': f"Hardware job stopped in {job['job_state']}"})
                break
            _report(store, state, job)
            _checkpoint(store, state, 'EVIDENCE_READY')
        elif phase == 'EVIDENCE_READY':
            spec = _approved(store, state, context)
            job = _job(store, state, context)
            report = _report(store, state, job)
            request = evidence_context(spec, report)
            result = _role(store, state, provider, 'evidence_review', request,
                           lambda value: validate_evidence_review(value, request))
            if result is None:
                break
            state['evidence_review'] = result[0]
            if job['job_state'] == 'FAIL':
                _checkpoint(store, state, 'FAIL')
            elif result[1]['decision'] == 'APPROVE' and job['acceptance_verdict'] == 'PASS':
                _checkpoint(store, state, 'PASS')
            else:
                _checkpoint(store, state, 'NEEDS_OPERATOR', {'code': 'evidence_rejected', 'message': 'Independent evidence review did not approve a complete acceptance'})
            break
        else:
            break
    return _view(store, state, False)


def _operate(directory, *, resume, provider, port, timeout, device_factory):
    _number(timeout, .1, 60, 'timeout')
    if provider is None:
        from .reasoning import CodexProvider
        provider = CodexProvider()
    store = SupervisorStore(directory)
    with store.lease(exclusive=True):
        state = _state(store)
        try:
            return _continue(store, state, provider, resume=resume, port=port, timeout=timeout, device_factory=device_factory)
        except (Exception, KeyboardInterrupt) as exc:
            error = ({'code': 'cancelled', 'message': 'Supervisor interrupted; resume will reconcile its durable job'}
                     if isinstance(exc, KeyboardInterrupt) else error_record(exc))
            _checkpoint(store, state, 'NEEDS_OPERATOR', error)
            return _view(store, state, False)


def run_supervisor(directory, *, provider=None, port=None, timeout=5, device_factory=None):
    """Execute authoring, review, hardware verification and review from one command."""
    return _operate(directory, resume=False, provider=provider, port=port, timeout=timeout, device_factory=device_factory)


def resume_supervisor(directory, *, provider=None, port=None, timeout=5, device_factory=None):
    """Continue a frozen plan and automatically reconcile an interrupted hardware job."""
    return _operate(directory, resume=True, provider=provider, port=port, timeout=timeout, device_factory=device_factory)
