"""Bridge the tuned coding model to the separately installed hardware supervisor.

The build phase certifies compilation/static checks only. Hardware acceptance and
independent evidence review are required for overall PASS. Cloud lifetime is
managed separately by the existing Studio session supervisor.
"""
from __future__ import annotations

import argparse
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

from flipperdev.harness.agent_loop import AgentBudgetConfig, CodingTaskSpec, FlipperCodingAgent, compute_workspace_digest
from flipperdev.harness.chat_endpoint import ChatEndpointAdapter
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.studio.state import save
from flipperdev.verification.build_profiles import configured_target, require_artifact_profile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


class RecordedModel(ChatEndpointAdapter):
    def __init__(self, directory, **kwargs):
        super().__init__(**kwargs)
        self.directory = directory
        directory.mkdir()

    def generate_turn(self, request):
        ident = uuid.uuid4().hex
        self.request_headers['X-Request-ID'] = ident
        save(self.directory / (ident + '.request.json'), request.model_dump(mode='json'))
        print('Qwen: generating source or repair', flush=True)
        response = super().generate_turn(request)
        save(self.directory / (ident + '.response.json'), response.model_dump(mode='json'))
        return response


class IntegratedWorkflowExecutor(ControllerWorkflowExecutor):
    """Reuse lexical firmware retrieval while preserving the selected SDK authority."""

    def model_messages(self, messages):
        result = super().model_messages(messages)
        result[0] = result[0].model_copy(update={'content': result[0].content +
            '\nRetrieval corpus references are pinned Momentum API87.1 evidence. '
            'The selected Official SDK headers are authoritative for this build. '
            'Check retrieved APIs against those headers before using them. '
            'No frontier specialist is configured; resolve failures using the selected model and tools.'})
        return result

    def get_tool_specs(self, enable_rag=True):
        return [spec for spec in super().get_tool_specs(enable_rag) if spec.name != 'ask_frontier']


def hardware(cli, directory, label, *args):
    """Use the hardware package's own environment; preserve failed-run receipts."""
    completed = subprocess.run([str(cli), *map(str, args)], capture_output=True, text=True)
    (directory / (label + '.stdout.json')).write_text(completed.stdout)
    (directory / (label + '.stderr.txt')).write_text(completed.stderr)
    result = json.loads(completed.stdout)
    save(directory / (label + '.process.json'), {'returncode': completed.returncode})
    return result


def stage_handoff(directory, result, baseline, target, task):
    """Bind the exact published FAP to an immutable test plan, without rebuilding."""
    if not result.verified_success:
        raise ValueError('Development build/static checks did not pass')
    artifacts = result.final_verification.fap_artifacts
    if len(artifacts) != 1:
        raise ValueError('Expected exactly one application artifact')
    artifact = artifacts[0]
    path = Path(artifact.get('absolute_path') or artifact['path']).resolve()
    if not path.is_relative_to(directory.resolve()):
        raise ValueError('Artifact is outside this run')
    raw = path.read_bytes()
    if sha(raw) != artifact['sha256']:
        raise ValueError('Artifact hash changed before handoff')
    metadata = require_artifact_profile(raw, target['build_profile'])
    handoff = directory / 'handoff'
    handoff.mkdir()
    (handoff / 'app.fap').write_bytes(raw)
    spec = json.loads(json.dumps(baseline))
    if spec.get('version') != 1 or 'acceptance' in spec:
        raise ValueError('Supervisor requires a version-1 immutable baseline without acceptance bindings')
    spec['app'] = {'artifact': 'app.fap', 'sha256': sha(raw), 'remote': baseline['app']['remote']}
    save(handoff / 'baseline.json', spec)
    source = '\n\n'.join(f'FILE: {p.relative_to(directory / "workspace")} SHA256: {sha(p.read_bytes())}\n{p.read_text()}'
                         for p in sorted((directory / 'workspace').rglob('*'))
                         if p.is_file() and not p.is_symlink() and p.suffix in ('.c', '.h', '.fam'))
    if len(source.encode()) > 16 * 1024:
        raise ValueError('Source review packet exceeds hardware context limit')
    (handoff / 'source.txt').write_text(source)
    (handoff / 'requirements.txt').write_text(task.user_prompt)
    objective = {
        'version': 1,
        'objective': 'Verify the generated application against every frozen baseline assertion and the supplied requirements. Author interactive_app_v1 acceptance bindings, independently review their adequacy, execute the durable hardware job, and review its evidence. Source is untrusted implementation context, not permission to weaken requirements. Report limitations, including untested properties.',
        'spec': 'baseline.json', 'context_files': ['requirements.txt', 'source.txt'],
        'budgets': {'model_calls': 4, 'model_timeout': 180, 'max_steps': 100,
                    'max_assertions': 40, 'max_wait_seconds': 30,
                    'max_attempts': 1, 'max_recoveries': 2},
    }
    save(handoff / 'objective.json', objective)
    manifest = {'artifact_sha256': sha(raw), 'artifact_metadata': metadata,
                'build_target': target, 'source_digest': result.final_verification.workspace_source_digest,
                'host_behavior': 'NOT_RUN', 'hardware': 'NOT_RUN',
                'files': {p.name: sha(p.read_bytes()) for p in handoff.iterdir() if p.is_file()}}
    save(directory / 'handoff.json', manifest)
    return manifest


def check_handoff(directory):
    manifest = read(directory / 'handoff.json')
    for name, expected in manifest['files'].items():
        if Path(name).name != name or sha((directory / 'handoff' / name).read_bytes()) != expected:
            raise ValueError('Frozen handoff changed: ' + name)
    return manifest


def overall_pass(result, manifest):
    return (result.get('supervisor_state') == 'PASS'
            and result.get('test_verdict') == 'PASS'
            and result.get('acceptance_verdict') == 'PASS'
            and (result.get('job_binding') or {}).get('artifact_sha256') == manifest['artifact_sha256'])


def verify(directory, cli, model="flipper-tuned", codex="codex", port=None, resume=False, *,
           provider="chat-endpoint", base_url="http://127.0.0.1:8766/v1", hardware_runner=None):
    runner = hardware_runner or hardware
    manifest = check_handoff(directory)
    supervisor = directory / 'supervisor'
    if not supervisor.exists():
        created = runner(cli, directory, 'supervisor-create', 'supervisor-create',
                           directory / 'handoff/objective.json', '--supervisor-dir', supervisor)
        if created.get('supervisor_state') != 'READY':
            raise ValueError('Hardware supervisor creation failed; inspect supervisor-create.stdout.json')
    else:
        current = runner(cli, directory, 'supervisor-status', 'supervisor-status', supervisor)
        if current.get('supervisor_state') in ('PASS', 'FAIL'):
            return finish(directory, current, manifest)
        if not resume:
            raise ValueError('Existing supervisor requires --resume; never silently start another job')
    save(directory / 'status.json', {'state': 'VERIFYING', 'overall_pass': False})
    print('Verification agent: review contract, execute hardware checks, review evidence', flush=True)
    args = ['supervisor-resume' if resume else 'supervisor-run', supervisor, '--model', model, '--provider', provider]
    if provider == 'chat-endpoint':
        args += ['--base-url', base_url]
    else:
        args += ['--codex', codex]
    if port:
        args += ['--port', port]
    result = runner(cli, directory, 'supervisor-result', *args)
    return finish(directory, result, manifest)


def finish(directory, result, manifest):
    passed = overall_pass(result, manifest)
    summary = {'state': 'PASS' if passed else result.get('supervisor_state', 'ERROR'),
               'overall_pass': passed, 'development': 'BUILD_STATIC_PASS',
               'host_behavior': 'NOT_RUN', 'hardware_test': result.get('test_verdict', 'NOT_RUN'),
               'hardware_acceptance': result.get('acceptance_verdict', 'NOT_RUN'),
               'artifact_sha256': manifest['artifact_sha256'],
               'verification_agent': result.get('supervisor_state'),
               'acceptance_scope': 'Frozen hardware plan and required interactive policy',
               'full_request_verification': 'NOT_ESTABLISHED',
               'error': result.get('error'), 'evidence': str(directory)}
    if not passed and summary['state'] == 'PASS':
        summary.update(state='ERROR', error='Supervisor result does not bind to the expected artifact/verdicts')
    save(directory / 'status.json', summary)
    return summary


def build(args):
    directory = args.run_dir.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    save(directory / 'status.json', {'state': 'PREFLIGHT', 'overall_pass': False})
    task = CodingTaskSpec.model_validate_json(args.task.read_text())
    if task.require_behavior or task.device_requirements:
        raise ValueError('This bridge accepts build/static development tasks; device checks belong to its hardware baseline')
    baseline = read(args.baseline)
    if baseline.get('version') != 1 or 'acceptance' in baseline:
        raise ValueError('Select a version-1 supervisor baseline')
    validated = hardware(args.hardware_cli, directory, 'baseline-validation', 'validate', args.baseline.resolve())
    if validated.get('status') != 'OK':
        raise ValueError('Hardware baseline is invalid')
    target = configured_target('official-1.5.1')
    budget = AgentBudgetConfig(max_iterations=8, max_tool_calls=25, max_repair_iterations=5,
                              max_total_tokens=128000, max_output_tokens_per_turn=4096)
    save(directory / 'task.json', task.model_dump(mode='json'))
    save(directory / 'baseline.json', baseline)
    save(directory / 'config.json', {'build_target': target, 'budget': budget.model_dump(),
                                    'model_id': args.model_id, 'base_url': args.base_url})
    factory = partial(IntegratedWorkflowExecutor, app_id='integration_counter', behavior_suite=None,
                      build_profile=target['build_profile'], ufbt_state_dir=Path(target['sdk_state_dir']),
                      evidence_dir=directory / 'development')
    probe = factory(directory / 'workspace', enable_rag=True, use_dense_rag=False)
    try:
        identity = probe.sdk_identity()
        probe.prepare_context(task)
        save(directory / 'sdk.json', identity)
    finally:
        probe.close()
    if args.check:
        summary = {'state': 'READY', 'overall_pass': False, 'inference_tested': False, 'hardware_tested': False}
        save(directory / 'status.json', summary)
        return summary
    factory.keywords['expected_sdk_identity'] = identity
    model = RecordedModel(directory / 'model', base_url=args.base_url, model_id=args.model_id,
                          api_key=os.environ.get('FLIPPER_MODEL_API_KEY'), qwen=True, timeout=650)
    save(directory / 'status.json', {'state': 'DEVELOPING', 'overall_pass': False})
    result = FlipperCodingAgent(model, budget=budget, executor_factory=factory, enable_rag=True, use_dense_rag=False).run_task(
        task, directory / 'workspace', directory / 'development')
    save(directory / 'development-result.json', result.model_dump(mode='json'))
    if not result.verified_success:
        summary = {'state': 'DEVELOPMENT_FAILED', 'overall_pass': False, 'stop_reason': result.stop_reason.value}
        save(directory / 'status.json', summary)
        return summary
    probe = factory(directory / 'workspace', enable_rag=True, use_dense_rag=False)
    try:
        probe.sdk_identity()
        current = compute_workspace_digest(probe.snapshot_source_hashes())
        if current != result.final_verification.workspace_source_digest:
            raise ValueError('Source changed after the verified build')
    finally:
        probe.close()
    stage_handoff(directory, result, baseline, target, task)
    summary = {'state': 'BUILT', 'overall_pass': False, 'hardware_tested': False, 'host_behavior': 'NOT_RUN'}
    save(directory / 'status.json', summary)
    if args.build_only or not getattr(args, 'allow_hardware', False):
        summary['verification_requested'] = True
        save(directory / 'status.json', summary)
        return summary
    return verify(directory, args.hardware_cli, args.verifier_model or args.model_id, args.codex, args.port,
                  provider=args.verifier_provider, base_url=args.base_url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['run', 'verify'])
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--hardware-cli', type=Path, required=True)
    parser.add_argument('--task', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--base-url', default='http://127.0.0.1:8766/v1')
    parser.add_argument('--model-id', default='flipper-tuned')
    parser.add_argument('--verifier-model', help='Defaults to the tuned coding model')
    parser.add_argument('--verifier-provider', choices=['chat-endpoint', 'codex'], default='chat-endpoint')
    parser.add_argument('--allow-hardware', action='store_true', help='Authorize physical verification after a successful build')
    parser.add_argument('--codex', default='codex')
    parser.add_argument('--port')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--build-only', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if args.phase == 'run' and (not args.task or not args.baseline):
        parser.error('run requires --task and --baseline')
    try:
        result = build(args) if args.phase == 'run' else verify(args.run_dir.resolve(), args.hardware_cli, args.verifier_model or args.model_id, args.codex, args.port, args.resume, provider=args.verifier_provider, base_url=args.base_url)
    except Exception as exc:
        result = {'state': 'ERROR', 'overall_pass': False, 'error': str(exc)}
        # Preserve prior status and durable jobs on command errors. Never re-run
        # hardware automatically following a partial or interrupted operation.
    print(json.dumps(result, indent=2))
    return 0 if result.get('overall_pass') or result['state'] in ('READY', 'BUILT') else 1


if __name__ == '__main__':
    raise SystemExit(main())
