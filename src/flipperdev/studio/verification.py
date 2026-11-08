"""Freeze a Studio artifact for the existing hardware supervisor.

Preparation is offline. Execution is a separate, explicitly authorized worker;
its status never overwrites the coding run's build/static result.
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from .state import ROOT, alive, read, save, event
from .inference import validate_inference, api_key, check_ready
from flipperdev.harness.agent_loop import AgentRunResult, CodingTaskSpec, compute_workspace_digest
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.integrated import stage_handoff, check_handoff, verify, hardware


def record_digest(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@contextmanager
def hardware_execution_lock():
    """Serialize device execution across Studio runs and server processes."""
    path = ROOT / '.local' / 'studio-hardware.lock'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another Studio hardware verification is running') from exc
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def hardware_cli():
    path = Path(os.environ.get('FLIPPER_HARDWARE_CLI', str(ROOT / 'hardware/.venv/bin/flipper-hw'))).resolve()
    if not path.is_file():
        raise ValueError('Install the hardware package or configure FLIPPER_HARDWARE_CLI')
    return path


def prepare_request(directory, data):
    directory = Path(directory).resolve()
    config = read(directory / 'config.json', {})
    status = read(directory / 'status.json', {})
    target = config.get('build_target') or {}
    if status.get('state') != 'passed' or not status.get('verified_success'):
        raise ValueError('Hardware verification requires a completed verified build')
    if target.get('build_profile') != 'official-1.5.1':
        raise ValueError('Hardware verification currently requires the Official 1.5.1 target')
    if (directory / 'verification').exists():
        raise ValueError('A frozen verification request already exists; do not replace its evidence')
    baseline_path = Path(str(data.get('baseline_path', '')))
    if not baseline_path.is_absolute() or not baseline_path.is_file():
        raise ValueError('Select an absolute path to a trusted hardware baseline JSON')
    result = AgentRunResult.model_validate(read(directory / 'result.json'))
    receipt = read(directory / 'build_target.json', {})
    if receipt.get('target') != target or not receipt.get('sdk_identity'):
        raise ValueError('Build SDK receipt does not match this run')
    inference = validate_inference(config['inference'])
    # Use the existing build-input hashing rules, including asset files.
    probe = ControllerWorkflowExecutor(directory / 'workspace', behavior_suite=None,
        evidence_dir=directory / 'evidence', build_profile=target['build_profile'],
        ufbt_state_dir=Path(target['sdk_state_dir']), expected_sdk_identity=receipt['sdk_identity'], enable_rag=False)
    try:
        probe.sdk_identity()
        hashes = probe.snapshot_source_hashes()
        if compute_workspace_digest(hashes) != result.final_verification.workspace_source_digest:
            raise ValueError('Source changed after the verified build')
    finally:
        probe.close()
    cli = hardware_cli()
    staging = Path(tempfile.mkdtemp(prefix='.verification-', dir=directory))
    try:
        baseline = read(baseline_path)
        workspace = staging / 'workspace'
        for name in hashes:
            destination = workspace / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            raw = (directory / 'workspace' / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != hashes[name]:
                raise ValueError('Source changed while freezing the verified build')
            destination.write_bytes(raw)
        artifacts = result.final_verification.fap_artifacts
        if len(artifacts) != 1:
            raise ValueError('Expected exactly one verified artifact')
        item = artifacts[0]
        source = Path(item.get('absolute_path') or item['path']).resolve()
        if not source.is_relative_to(directory) or hashlib.sha256(source.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('Artifact path or hash mismatch')
        copied = staging / 'generated.fap'
        shutil.copyfile(source, copied)
        staged_result = result.model_copy(update={'final_verification': result.final_verification.model_copy(update={
            'fap_artifacts': [{**item, 'absolute_path': str(copied), 'path': str(copied)}]})})
        task = CodingTaskSpec(task_id=config['id'], title=config['title'], task_kind='synthesis', user_prompt=config['prompt'])
        manifest = stage_handoff(staging, staged_result, baseline, target, task)
        # The submitted baseline may have been copied from another directory.
        # Its relative project locator is irrelevant: test the exact compiled
        # artifact while retaining every original assertion and expectation.
        validated = hardware(cli, staging, 'baseline-validation', 'validate', staging / 'handoff/baseline.json')
        if validated.get('status') != 'OK':
            raise ValueError('Hardware baseline is invalid')
        if any(hashlib.sha256((directory / 'workspace' / name).read_bytes()).hexdigest() != digest
               for name, digest in hashes.items()):
            raise ValueError('Source changed while freezing the verified build')
        verification_config = {'provider': 'chat-endpoint', 'inference': inference, 'hardware_cli': str(cli),
            'port': os.environ.get('FLIPPER_HARDWARE_PORT'), 'artifact_sha256': manifest['artifact_sha256']}
        if 'repair_policy' in data:
            from .repair import validate_policy
            verification_config['repair_policy'] = validate_policy(data['repair_policy'])
        save(staging / 'config.json', verification_config)
        save(staging / 'status.json', {'state': 'AWAITING_AUTHORIZATION', 'overall_pass': False})
        staging.rename(directory / 'verification')
        request = {'state': 'AWAITING_AUTHORIZATION', 'artifact_sha256': manifest['artifact_sha256'],
            'baseline_path': str(baseline_path), 'provider': 'chat-endpoint', 'model_id': inference['model_id'],
            'requirements': config['prompt'], 'scope': 'Frozen baseline assertions; no physical operations performed'}
        save(directory / 'verification-request.json', request)
        event(directory, 'Hardware verification request prepared; awaiting explicit execution')
        return request
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def launch_verification(directory, data):
    if data.get('confirm_hardware') is not True:
        raise ValueError('Explicit hardware execution confirmation is required')
    directory = Path(directory)
    verification = directory / 'verification'
    config = read(verification / 'config.json', {})
    status = read(verification / 'status.json', {})
    if status.get('state') != 'AWAITING_AUTHORIZATION':
        raise ValueError('Only a prepared request can start; existing jobs require explicit CLI resume')
    manifest = check_handoff(verification)
    if manifest['artifact_sha256'] != config['artifact_sha256']:
        raise ValueError('Verification configuration does not bind to the frozen artifact')
    readiness = check_ready(config['inference'])
    save(verification / 'inference-readiness.json', readiness)
    if not readiness['ready']:
        raise ValueError(readiness.get('error', 'Inference is not ready'))
    # The worker separately claims this authorization once and locks the device.
    save(verification / 'authorization.json', {'authorized': True, 'artifact_sha256': config['artifact_sha256'],
        'config_sha256': record_digest(config), 'handoff_sha256': record_digest(manifest)})
    save(verification / 'status.json', {'state': 'starting', 'overall_pass': False})


def run(directory):
    directory = Path(directory)
    verification = directory / 'verification'
    if read(verification / 'status.json', {}).get('state') != 'starting':
        return
    # A durable exclusive claim prevents duplicate workers from replaying an
    # authorization, including after a crash. Recovery uses explicit CLI resume.
    try:
        with (verification / 'execution-claim.json').open('x') as claim:
            json.dump({'pid': os.getpid()}, claim)
    except FileExistsError:
        return
    try:
        config = read(verification / 'config.json')
        authorization = read(verification / 'authorization.json', {})
        if authorization.get('authorized') is not True or authorization.get('artifact_sha256') != config['artifact_sha256']:
            raise ValueError('No authorization for this frozen artifact')
        manifest = check_handoff(verification)
        if manifest['artifact_sha256'] != authorization['artifact_sha256']:
            raise ValueError('Authorization does not bind to the frozen artifact')
        if (record_digest(config) != authorization.get('config_sha256')
                or record_digest(manifest) != authorization.get('handoff_sha256')):
            raise ValueError('Authorized verification configuration or handoff changed')
        save(verification / 'worker_pid.json', {'pid': os.getpid()})
        inference = validate_inference(config['inference'])
        secret = api_key(inference)
        if secret:
            os.environ['FLIPPER_MODEL_API_KEY'] = secret
        else:
            os.environ.pop('FLIPPER_MODEL_API_KEY', None)
        with hardware_execution_lock():
            if (directory / 'cancel').exists():
                save(verification / 'status.json', {'state': 'CANCELLED', 'overall_pass': False})
                return
            event(directory, 'Hardware supervisor: tuned-model contract review and real device assertions')
            if 'repair_policy' in config:
                from .repair import run_feedback
                result = run_feedback(directory, config)
            else:
                from .repair import RunBudget, validate_policy
                budget = RunBudget(directory, validate_policy({'max_repairs': 0}))
                result = verify(verification, Path(config['hardware_cli']), inference['model_id'],
                    port=config.get('port'), provider='chat-endpoint', base_url=inference['base_url'],
                    hardware_runner=budget.hardware)
        event(directory, 'Hardware verification: ' + result['state'])
    except Exception as exc:
        from .repair import BudgetStopped
        state = 'CANCELLED' if (directory / 'cancel').exists() else ('BUDGET_EXHAUSTED' if isinstance(exc, BudgetStopped) else 'ERROR')
        save(verification / 'status.json', {'state': state, 'overall_pass': False, 'error': str(exc)})
        event(directory, 'Hardware verification error: ' + str(exc))


def verification_status(directory):
    verification = Path(directory) / 'verification'
    status = read(verification / 'status.json')
    if status and status.get('state') in ('starting', 'VERIFYING', 'REPAIRING'):
        pid = read(verification / 'worker_pid.json', {}).get('pid')
        if not alive(pid):
            return {**status, 'state': 'INTERRUPTED', 'overall_pass': False,
                    'error': 'Verification worker exited; inspect durable supervisor before explicit resume'}
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    run(parser.parse_args().directory)


if __name__ == '__main__':
    main()
