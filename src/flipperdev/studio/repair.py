"""Bounded repairs of implementation defects against one independently frozen contract.

The coding model sees observations, never receives a tool that edits the contract,
and cannot provide hardware verdicts. Attempts keep their own source/build/device
receipts. The cost guard is an elapsed-time estimate, not a provider billing cap.
"""
from contextlib import contextmanager
from functools import partial
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import shutil
import subprocess
import threading
import time
import urllib.request

from .state import event, read, save
from .inference import api_key
from flipperdev.harness.agent_loop import AgentBudgetConfig, CodingTaskSpec, FlipperCodingAgent
from flipperdev.harness.chat_endpoint import open_endpoint
from flipperdev.harness.integrated import check_handoff, sha, verify
from flipperdev.verification.build_profiles import require_artifact_profile


def validate_policy(value=None):
    value = {} if value is None else value
    defaults = dict(max_repairs=2, max_seconds=3600, max_total_tokens=128000,
                    max_estimated_gpu_usd=5.0, gpu_hourly_usd=0.0)
    if not isinstance(value, dict) or set(value) - set(defaults):
        raise ValueError('Invalid hardware repair policy fields')
    policy = {**defaults, **value}
    for name, low, high in [('max_repairs', 0, 3), ('max_seconds', 1, 7200), ('max_total_tokens', 1, 2000000)]:
        if type(policy[name]) is not int or not low <= policy[name] <= high:
            raise ValueError('Invalid repair policy ' + name)
    for name in ('max_estimated_gpu_usd', 'gpu_hourly_usd'):
        if type(policy[name]) not in (int, float) or not math.isfinite(policy[name]) or policy[name] < 0:
            raise ValueError('Invalid repair policy ' + name)
    if policy['max_estimated_gpu_usd'] <= 0:
        raise ValueError('Estimated cost budget must be positive')
    return policy


class BudgetStopped(RuntimeError):
    pass


class _BudgetInterrupt(BaseException):
    pass


@contextmanager
def interruptible_work(budget):
    """Interrupt compiler/RAG work as well as model waits in the isolated job process."""
    import signal
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError('Repair execution requires its dedicated worker process main thread')
    previous_handler = signal.getsignal(signal.SIGALRM)
    previous_timer = signal.getitimer(signal.ITIMER_REAL)
    def check(signum, frame):
        try:
            budget.check()
        except BudgetStopped as exc:
            raise _BudgetInterrupt(str(exc)) from exc
    signal.signal(signal.SIGALRM, check)
    signal.setitimer(signal.ITIMER_REAL, 0.1, 0.1)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, *previous_timer)
        signal.signal(signal.SIGALRM, previous_handler)


class RunBudget:
    def __init__(self, directory, policy, initial_tokens=0, clock=time.monotonic):
        self.directory, self.policy, self.clock = Path(directory), policy, clock
        self.started = clock()
        self.tokens = initial_tokens
        self.lock = threading.Lock()
        self.reason = None

    def remaining_seconds(self):
        seconds = self.policy['max_seconds'] - (self.clock() - self.started)
        rate = self.policy['gpu_hourly_usd']
        if rate:
            seconds = min(seconds, self.policy['max_estimated_gpu_usd'] * 3600 / rate - (self.clock() - self.started))
        return seconds

    def check(self):
        if (self.directory / 'cancel').exists():
            self.reason = 'CANCELLED'
        elif self.remaining_seconds() <= 0:
            self.reason = 'TIME_OR_ESTIMATED_COST_BUDGET'
        elif self.tokens >= self.policy['max_total_tokens']:
            self.reason = 'TOKEN_BUDGET'
        if self.reason:
            raise BudgetStopped(self.reason)

    def snapshot(self):
        elapsed = self.clock() - self.started
        return dict(elapsed_seconds=elapsed, accounted_tokens=self.tokens,
                    estimated_gpu_usd=elapsed * self.policy['gpu_hourly_usd'] / 3600 if self.policy['gpu_hourly_usd'] else None,
                    cost_tracking='estimated' if self.policy['gpu_hourly_usd'] else 'unknown',
                    estimated_cost_bound_enforced=bool(self.policy['gpu_hourly_usd']),
                    budget_scope='hardware verification and feedback repair; recorded generation tokens included; generation time excluded',
                    gpu_cost_basis='elapsed wall time at configured hourly estimate; not a billing limit',
                    token_basis='provider usage, or conservative UTF-8 bytes plus output allowance when missing',
                    stop_reason=self.reason)

    def hardware(self, cli, directory, label, *args):
        """Keep CLI receipts and terminate the whole child group on cancellation/deadline."""
        self.check()
        process = subprocess.Popen([str(cli), *map(str, args)], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            while True:
                try:
                    stdout, stderr = process.communicate(timeout=min(0.2, max(0.01, self.remaining_seconds())))
                    break
                except subprocess.TimeoutExpired:
                    self.check()
        except BaseException:
            import os
            import signal
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                stdout, stderr = process.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stdout, stderr = process.communicate()
            (directory / (label + '.stdout.json')).write_text(stdout)
            (directory / (label + '.stderr.txt')).write_text(stderr)
            save(directory / (label + '.process.json'), {'returncode': process.returncode, 'interrupted': True})
            raise
        (directory / (label + '.stdout.json')).write_text(stdout)
        (directory / (label + '.stderr.txt')).write_text(stderr)
        save(directory / (label + '.process.json'), {'returncode': process.returncode})
        self.check()
        return json.loads(stdout)


@contextmanager
def metered_endpoint(inference, budget):
    """Admission guard shared by coding and hardware requests, with no provider substitution.

    UTF-8 body bytes conservatively bound tokenizer input; output allowance is
    reserved before a call. Missing/invalid usage retains the full reservation.
    """
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            reserved = 0
            try:
                if self.path != '/v1/chat/completions':
                    raise ValueError('Invalid model endpoint path')
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 4 * 1024 * 1024:
                    raise ValueError('Invalid model request length')
                raw = self.rfile.read(length)
                request = json.loads(raw)
                output = request.get('max_tokens')
                if type(output) is not int or output < 1 or request.get('model') != inference['model_id']:
                    raise ValueError('Invalid model identity or output budget')
                reserved = len(raw) + output
                with budget.lock:
                    budget.check()
                    if budget.tokens + reserved > budget.policy['max_total_tokens']:
                        budget.reason = 'TOKEN_BUDGET'
                        raise BudgetStopped(budget.reason)
                    budget.tokens += reserved
                headers = {'Content-Type': 'application/json'}
                secret = api_key(inference)
                if secret:
                    headers['Authorization'] = 'Bearer ' + secret
                upstream = urllib.request.Request(inference['base_url'].rstrip('/') + '/chat/completions', data=raw, headers=headers)
                with open_endpoint(upstream, timeout=max(0.01, min(650, budget.remaining_seconds()))) as response:
                    data = response.read(8 * 1024 * 1024)
                result = json.loads(data)
                usage = result.get('usage', {})
                prompt, completion = usage.get('prompt_tokens'), usage.get('completion_tokens')
                if type(prompt) is int and type(completion) is int and prompt >= 0 and completion >= 0:
                    with budget.lock:
                        budget.tokens += max(0, prompt + completion) - reserved
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                self.send_response(429 if budget.reason else 502)
                self.end_headers()
                self.wfile.write(b'{"error":"Studio model budget or endpoint failure"}')
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {**inference, 'base_url': f'http://127.0.0.1:{server.server_port}/v1', 'api_key_env': None}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def contract_digest(spec):
    frozen = json.loads(json.dumps(spec))
    frozen['app'].pop('sha256', None)
    frozen['app'].pop('artifact', None)
    return hashlib.sha256(json.dumps(frozen, sort_keys=True).encode()).hexdigest()


def implementation_failure(job, packet):
    """Only failed deterministic observations admit source repair, never transport errors."""
    if job.get('job_state') != 'FAIL' or job.get('test_verdict') != 'FAIL':
        return False
    attempts = job.get('attempts') or []
    if not attempts or not packet.get('failure_observations'):
        return False
    return not any(attempts[-1].get(key) for key in ('error', 'engine_error', 'cleanup_errors'))


def failure_signature(job, packet):
    return hashlib.sha256(json.dumps(packet.get('failure_observations', []), sort_keys=True).encode()).hexdigest()


def failure_packet(verification, job):
    packet = {'job': job, 'failure_observations': []}
    reports = sorted((verification / 'supervisor/job').glob('attempts/*/report.json'))
    if not reports:
        reports = sorted((verification / 'job').glob('attempts/*/report.json'))
    if reports:
        raw = reports[-1].read_bytes()
        report = json.loads(raw)
        packet['report_sha256'] = sha(raw)
        packet['failure_observations'] = [
            {key: row[key] for key in ('step', 'check', 'expected', 'observed', 'status') if key in row}
            for row in report.get('assertions', []) if row.get('status') == 'FAIL']
        packet['failed_policy_checks'] = [
            {key: row[key] for key in ('id', 'status', 'reason') if key in row}
            for row in (report.get('acceptance') or {}).get('checks', []) if row.get('status') != 'PASS']
        packet['report'] = report if len(raw) <= 48000 else {'truncated': True, 'bytes': len(raw), 'prefix': raw[:48000].decode(errors='replace')}
    return packet


def repair_build(directory, previous_workspace, attempt, evidence_packet, budget, inference):
    """Use the same model/controller/RAG/compiler runtime for a targeted source repair."""
    from .worker import JournalAdapter, ProgressExecutor, select_headers
    config = read(directory / 'config.json')
    receipt = read(directory / 'build_target.json')
    target = receipt['target']
    workspace = attempt / 'workspace'
    shutil.copytree(previous_workspace, workspace)
    initial = {str(p.relative_to(workspace)): p.read_text() for p in workspace.rglob('*')
               if p.is_file() and not p.is_symlink() and p.suffix in ('.c', '.h', '.fam')}
    frozen_requirements = directory / 'verification/handoff/requirements.txt'
    original_prompt = frozen_requirements.read_text() if frozen_requirements.exists() else config['prompt']
    if original_prompt != config['prompt']:
        raise ValueError('Original requirements changed after hardware handoff')
    prompt = original_prompt + '\n\nRepair implementation defects demonstrated by this immutable hardware evidence. Preserve the original requirements and all independent acceptance expectations. Modify source only; do not change tests or invent observations.\n' + json.dumps(evidence_packet)
    task = CodingTaskSpec(task_id=config['id'], title=config['title'], task_kind='repair', user_prompt=prompt,
                          initial_files=initial, sdk_headers=select_headers(config['prompt'], target['sdk_state_dir']))
    save(attempt / 'task.json', task.model_dump(mode='json'))
    model = JournalAdapter(inference['base_url'], inference['model_id'], qwen=inference['qwen'], timeout=max(1, min(650, budget.remaining_seconds())))
    model.directory = attempt
    factory = partial(ProgressExecutor, app_id='studio_' + config['id'][:12], behavior_suite=None,
                      evidence_dir=attempt / 'evidence', expected_sdk_identity=receipt['sdk_identity'],
                      build_profile=target['build_profile'], ufbt_state_dir=Path(target['sdk_state_dir']))
    agent = FlipperCodingAgent(model, budget=AgentBudgetConfig(max_iterations=8, max_total_tokens=max(1, budget.policy['max_total_tokens'] - budget.tokens)),
                              executor_factory=factory, enable_rag=True, use_dense_rag=False,
                              should_stop=lambda: budget.reason is not None or (directory / 'cancel').exists() or budget.remaining_seconds() <= 0)
    with interruptible_work(budget):
        result = agent.run_task(task, workspace, attempt / 'evidence')
    save(attempt / 'result.json', result.model_dump(mode='json'))
    if not result.verified_success:
        return None
    artifacts = result.final_verification.fap_artifacts
    if len(artifacts) != 1:
        raise ValueError('Repair did not produce exactly one verified FAP')
    item = artifacts[0]
    source = Path(item.get('absolute_path') or item['path']).resolve()
    if not source.is_relative_to(attempt.resolve()) or sha(source.read_bytes()) != item['sha256']:
        raise ValueError('Repaired artifact path/hash mismatch')
    require_artifact_profile(source.read_bytes(), target['build_profile'])
    artifact = attempt / 'app.fap'
    artifact.write_bytes(source.read_bytes())
    return {'artifact': artifact, 'sha256': item['sha256'], 'source_digest': result.final_verification.workspace_source_digest,
            'workspace': workspace, 'result': result.model_dump(mode='json')}


def frozen_retest(attempt, approved, candidate, cli, port, budget):
    spec = json.loads(json.dumps(approved))
    spec['app']['artifact'], spec['app']['sha256'] = 'app.fap', candidate['sha256']
    if contract_digest(spec) != contract_digest(approved):
        raise ValueError('Immutable hardware acceptance contract changed')
    if sha(candidate['artifact'].read_bytes()) != candidate['sha256']:
        raise ValueError('Artifact hash mismatch before retest')
    save(attempt / 'approved-spec.json', spec)
    created = budget.hardware(cli, attempt, 'job-create', 'job-create', attempt / 'approved-spec.json',
                              '--job-dir', attempt / 'job', '--max-attempts', '1')
    if created.get('job_state') != 'READY':
        raise ValueError('Hardware retry did not create READY job')
    args = ['job-run', attempt / 'job']
    if port:
        args += ['--port', port]
    result = budget.hardware(cli, attempt, 'job-result', *args)
    manifest = result.get('manifest') or {}
    if (manifest.get('artifact') or {}).get('sha256') != candidate['sha256']:
        raise ValueError('Hardware retry artifact hash mismatch')
    if contract_digest(read(attempt / 'approved-spec.json')) != contract_digest(approved):
        raise ValueError('Immutable hardware acceptance contract changed during retest')
    return result


def run_feedback(directory, config, *, first_verify=None, build_repair=None, retest=None, budget=None):
    """Run once under the caller's exclusive device lease and single-use authorization."""
    directory = Path(directory)
    verification = directory / 'verification'
    policy = validate_policy(config.get('repair_policy', {'max_repairs': 0}))
    initial = read(directory / 'result.json', {})
    used = initial.get('total_prompt_tokens', 0) + initial.get('total_completion_tokens', 0)
    plan = read(directory / 'plan.json', {}).get('usage', {})
    used += plan.get('prompt_tokens', 0) + plan.get('completion_tokens', 0)
    budget = budget or RunBudget(directory, policy, used)
    report = {'version': 1, 'policy': policy, 'attempts': [], 'overall_pass': False,
              'original_requirements': read(directory / 'config.json', {}).get('prompt', ''),
              'full_request_verification': 'NOT_ESTABLISHED',
              'limitations': ['An inference request already submitted may complete after cancellation; no further calls are admitted.',
                              'Generation time precedes this phase budget. Unknown GPU rate does not enforce a cost bound.',
                              'Repair retries use deterministic assertions under the independently approved frozen contract; no new model evidence review is claimed.'],
              'scope': 'Immutable independently approved hardware contract; build/static checks; untested properties remain unverified'}
    first_verify = first_verify or verify
    build_repair, retest = build_repair or repair_build, retest or frozen_retest
    try:
        endpoint_url = config['inference']['base_url']
        if not policy['gpu_hourly_usd'] and not endpoint_url.startswith(('http://127.0.0.1:', 'http://localhost:')):
            raise ValueError('Remote inference requires a known GPU hourly estimate to enforce the requested estimated cost guard')
        with metered_endpoint(config['inference'], budget) as inference:
            budget.check()
            result = first_verify(verification, Path(config['hardware_cli']), inference['model_id'], port=config.get('port'),
                                  provider='chat-endpoint', base_url=inference['base_url'], hardware_runner=budget.hardware)
            budget.check()
            manifest = check_handoff(verification)
            report['attempts'].append({'number': 0, 'artifact_sha256': manifest['artifact_sha256'],
                                       'source_digest': manifest['source_digest'], 'summary': result, 'directory': str(verification)})
            if result.get('overall_pass') is True:
                report.update(state='PASS', overall_pass=True, stop_reason='HARDWARE_CONTRACT_PASSED')
                return report
            budget.check()
            # Read the durable deterministic job, including original failure receipts.
            job = budget.hardware(Path(config['hardware_cli']), verification, 'repair-job-status', 'job-status', verification / 'supervisor/job')
            approved = read(verification / 'supervisor/inputs/approved-spec.json')
            packet = failure_packet(verification, job)
            if not approved or not implementation_failure(job, packet):
                report.update(state='FAIL', stop_reason='NOT_A_CORRECTABLE_IMPLEMENTATION_FAILURE')
                return report
            if ((job.get('manifest') or {}).get('artifact') or {}).get('sha256') != manifest['artifact_sha256'] or approved['app']['sha256'] != manifest['artifact_sha256']:
                raise ValueError('Initial hardware job/contract artifact hash mismatch')
            contract_hash = contract_digest(approved)
            report['immutable_contract_sha256'] = contract_hash
            save(verification / 'repair-contract.json', approved)
            seen_failures = {failure_signature(job, packet)}
            seen_sources = {manifest['source_digest']}
            previous_workspace = verification / 'workspace'
            packet_directory = verification
            for number in range(1, policy['max_repairs'] + 1):
                budget.check()
                if contract_digest(read(verification / 'repair-contract.json')) != contract_hash:
                    raise ValueError('Frozen acceptance contract changed')
                attempt = verification / 'repairs' / f'{number:04d}'
                attempt.mkdir(parents=True, exist_ok=False)
                packet = failure_packet(packet_directory, job)
                save(attempt / 'failure-evidence.json', packet)
                save(verification / 'status.json', {'state': 'REPAIRING', 'overall_pass': False, 'repair_attempts': number})
                event(directory, f'Hardware implementation defect: Qwen repair {number}/{policy["max_repairs"]}')
                row = {'number': number, 'directory': str(attempt)}
                report['attempts'].append(row)
                candidate = build_repair(directory, previous_workspace, attempt, packet, budget, inference)
                budget.check()
                if candidate is None:
                    report.update(state='FAIL', stop_reason='REPAIR_BUILD_FAILED')
                    return report
                row.update(artifact_sha256=candidate['sha256'], source_digest=candidate['source_digest'])
                if candidate['source_digest'] in seen_sources:
                    report.update(state='FAIL', stop_reason='SOURCE_NON_PROGRESS')
                    return report
                seen_sources.add(candidate['source_digest'])
                save(verification / 'status.json', {'state': 'VERIFYING', 'overall_pass': False, 'repair_attempts': number})
                job = retest(attempt, approved, candidate, Path(config['hardware_cli']), config.get('port'), budget)
                budget.check()
                if ((job.get('manifest') or {}).get('artifact') or {}).get('sha256') != candidate['sha256']:
                    raise ValueError('Hardware retry artifact hash mismatch')
                row['hardware'] = job
                passed = job.get('job_state') == job.get('test_verdict') == job.get('acceptance_verdict') == 'PASS'
                if passed:
                    # No supervisor PASS is fabricated for a deterministic retry.
                    row['verification_agent'] = 'DETERMINISTIC_FROZEN_CONTRACT'
                    report.update(state='HARDWARE_PASS', overall_pass=True, stop_reason='FROZEN_HARDWARE_CONTRACT_PASSED',
                                  latest_source_directory=str(candidate['workspace']), artifact_sha256=candidate['sha256'],
                                  source_digest=candidate['source_digest'])
                    save(directory / 'latest-result.json', candidate['result'])
                    receipt = read(directory / 'build_target.json')
                    save(directory / 'artifacts.json', [{'path': str(candidate['artifact'].relative_to(directory)), 'sha256': candidate['sha256'],
                         'build_target': receipt['target'], 'sdk_identity': receipt['sdk_identity'],
                         'target': require_artifact_profile(candidate['artifact'].read_bytes(), receipt['target']['build_profile'])}])
                    return report
                packet = failure_packet(attempt, job)
                if not implementation_failure(job, packet):
                    report.update(state='FAIL', stop_reason='NOT_A_CORRECTABLE_IMPLEMENTATION_FAILURE')
                    return report
                signature = failure_signature(job, packet)
                if signature in seen_failures:
                    report.update(state='FAIL', stop_reason='REPEATED_HARDWARE_FAILURE')
                    return report
                seen_failures.add(signature)
                previous_workspace, packet_directory = candidate['workspace'], attempt
                save(verification / 'repair-report.json', {**report, 'budget': budget.snapshot()})
            report.update(state='FAIL', stop_reason='MAX_REPAIRS')
            return report
    except (BudgetStopped, _BudgetInterrupt) as exc:
        report.update(state='CANCELLED' if str(exc) == 'CANCELLED' else 'BUDGET_EXHAUSTED', stop_reason=str(exc))
        return report
    except Exception as exc:
        report.update(state='ERROR', stop_reason=type(exc).__name__, error=str(exc))
        return report
    finally:
        report['budget'] = budget.snapshot()
        report['repair_attempts'] = max(0, len(report['attempts']) - 1)
        save(verification / 'repair-report.json', report)
        if report.get('state') != 'PASS':
            save(verification / 'status.json', {key: value for key, value in report.items() if key != 'attempts'})
