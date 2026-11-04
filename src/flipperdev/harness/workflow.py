"""Run the existing coding loop with SDK grounding and independent acceptance."""
import argparse
from functools import partial
import json
import os
from pathlib import Path
import uuid

from flipperdev.harness.agent_loop import AgentBudgetConfig, CodingTaskSpec, FlipperCodingAgent
from flipperdev.harness.behavior import BehaviorSuite
from flipperdev.harness.build_workflow import FrontierBudget
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.chat_endpoint import ChatEndpointAdapter
from flipperdev.harness.codex_subscription import CodexSubscriptionAdapter


def endpoint(prefix, qwen=False):
    base = os.environ.get(prefix + '_BASE_URL')
    model_key = 'FLIPPER_MODEL_ID' if prefix == 'FLIPPER_MODEL' else prefix + '_MODEL_ID'
    model = os.environ.get(model_key)
    if not base or not model:
        raise ValueError(f'Set {prefix}_BASE_URL (including /v1) and {model_key}')
    return ChatEndpointAdapter(base, model, os.environ.get(prefix + '_API_KEY'), qwen=qwen, timeout=float(os.environ.get(prefix + '_TIMEOUT_SECONDS', '650' if qwen else '180')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', type=Path, required=True)
    parser.add_argument('--suite', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--app-id', help='Controller-generated manifest app ID; defaults to sanitized task ID')
    parser.add_argument('--max-iterations', type=int, default=12)
    parser.add_argument('--max-total-tokens', type=int, default=128000)
    parser.add_argument('--frontier', action='store_true', help='Enable frontier assistance (default: Astra 6 via Codex subscription)')
    parser.add_argument('--frontier-provider', choices=['codex-subscription', 'chat-endpoint'], default='codex-subscription')
    parser.add_argument('--rag', action='store_true', help='Also query the existing indexed documentation corpus')
    parser.add_argument('--check', action='store_true', help='Validate SDK and suite without model API calls')
    args = parser.parse_args()
    task = CodingTaskSpec.model_validate_json(args.task.read_text()).model_copy(update={'require_behavior': True})
    raw = json.loads(args.suite.read_text())
    raw['driver'] = (args.suite.resolve().parent / raw['driver']).resolve()
    suite = BehaviorSuite.model_validate(raw)
    evidence = args.evidence.resolve() / uuid.uuid4().hex
    factory = partial(ControllerWorkflowExecutor, app_id=args.app_id, behavior_suite=suite, evidence_dir=evidence, frontier_budget=FrontierBudget())
    if args.check:
        executor = factory(args.workspace, enable_rag=args.rag, use_dense_rag=False)
        try:
            executor.prepare_context(task)
            print(json.dumps({'sdk_and_suite_ready': True, 'evidence': str(evidence), 'inference_tested': False}))
        finally:
            executor.close()
        return
    primary = endpoint('FLIPPER_MODEL', qwen=True)
    frontier = None
    if args.frontier:
        frontier = CodexSubscriptionAdapter(executable=os.environ.get('FLIPPER_CODEX_BIN')) if args.frontier_provider == 'codex-subscription' else endpoint('FLIPPER_FRONTIER')
    factory.keywords['frontier'] = frontier
    agent = FlipperCodingAgent(primary, budget=AgentBudgetConfig(max_total_tokens=args.max_total_tokens, max_iterations=args.max_iterations), executor_factory=factory, enable_rag=args.rag, use_dense_rag=False)
    result = agent.run_task(task, args.workspace, evidence)
    print(result.model_dump_json(indent=2))
    raise SystemExit(0 if result.verified_success else 1)


if __name__ == '__main__':
    main()
