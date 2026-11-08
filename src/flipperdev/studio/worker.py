import argparse
from functools import partial
import os
import hashlib
import shutil
from pathlib import Path
import uuid
from .state import ROOT, read, save, event
from .inference import configured_inference, validate_inference, check_ready, api_key
from flipperdev.harness.agent_loop import AgentBudgetConfig, CodingTaskSpec, FlipperCodingAgent
from flipperdev.harness.behavior import BehaviorSuite
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.chat_endpoint import ChatEndpointAdapter
from flipperdev.harness.model_contract import ModelTurnRequest, ConversationMessage, Role, TerminationReason

from flipperdev.verification.build_profiles import configured_target, require_artifact_profile

class JournalAdapter(ChatEndpointAdapter):
    def generate_turn(self, request):
        key=uuid.uuid4().hex
        self.request_headers['X-Request-ID']=key
        event(self.directory,'Qwen generating source / repair')
        save(self.directory/(key+'-request.json'),request.model_dump(mode='json'))
        response=super().generate_turn(request)
        save(self.directory/(key+'-response.json'),response.model_dump(mode='json'))
        return response

class ProgressExecutor(ControllerWorkflowExecutor):
    def execute_tool_call(self, call):
        event(self.evidence_dir.parent,'Tool: '+call.tool_name)
        return super().execute_tool_call(call)
    def build_log_path(self, call_id):
        event(self.evidence_dir.parent,'Compiling against pinned firmware SDK')
        return super().build_log_path(call_id)
    def request_frontier_help(self, task, reason):
        event(self.evidence_dir.parent,'Astra assistance: '+str(reason))
        return super().request_frontier_help(task,reason)
    def verify_behavior(self, *args, **kwargs):
        event(self.evidence_dir.parent,'Checking independent behavior suite' if self.behavior_suite else 'Behavior not tested: custom project')
        return super().verify_behavior(*args,**kwargs)

def select_headers(prompt, sdk_state_dir=None):
    paths=['furi/furi.h','furi/core/base.h']
    if any(word in prompt.lower() for word in ('screen','gui','button','display','gauge','menu')):
        paths += ['furi/core/message_queue.h','furi/core/mutex.h','applications/services/gui/view_port.h','applications/services/gui/gui.h','applications/services/input/input.h','applications/services/gui/canvas.h','targets/f7/furi_hal/furi_hal_resources.h']
    selected=[];size=0
    for path in paths:
        file=Path(sdk_state_dir or ROOT/'.ufbt')/'current/sdk_headers/f7_sdk'/path
        if file.exists() and size+file.stat().st_size<=46000:
            selected.append(path);size+=file.stat().st_size
    return selected or ['furi/furi.h']

def run(directory):
    directory=Path(directory)
    workspace=directory/'workspace';evidence=directory/'evidence'
    save(directory/'status.json',{'state':'running','pid':os.getpid()})
    event(directory,'Preparing controller, pinned SDK and source context')
    try:
        if (directory/'cancel').exists():
            save(directory/'status.json',{'state':'stopped','pid':os.getpid()});return
        config=read(directory/'config.json')
        target=config.get('build_target') or configured_target()
        selected_target=configured_target(target['build_profile'])
        if target != selected_target: raise ValueError('Configured SDK target changed since run creation')
        suite=None
        if config['profile']=='gauge':
            example=ROOT/'examples/build_workflow/gauge'
            raw=read(example/'draw_suite.json');raw['driver']=(example/raw['driver']).resolve();suite=BehaviorSuite.model_validate(raw)
            task=CodingTaskSpec.model_validate(read(example/'task.json'))
            task=task.model_copy(update={'user_prompt':task.user_prompt+'\nAdditional request: '+config['prompt'],'require_behavior':True})
        else:
            task=CodingTaskSpec(task_id=config['id'],title=config['title'],task_kind='synthesis',user_prompt=config['prompt'],sdk_headers=select_headers(config['prompt'],target['sdk_state_dir']))
        initial={}
        if workspace.exists():
            for f in workspace.rglob('*'):
                if f.is_file() and not f.is_symlink() and f.suffix in ('.c','.h','.fam'): initial[str(f.relative_to(workspace))]=f.read_text()
        task=task.model_copy(update={'initial_files':initial})
        # Validate the selected SDK before the first model request.
        probe=ProgressExecutor(workspace,app_id='studio_'+config['id'][:12],behavior_suite=suite,evidence_dir=evidence,build_profile=target['build_profile'],ufbt_state_dir=Path(target['sdk_state_dir']),enable_rag=False)
        try:
            sdk_identity=probe.sdk_identity()
            save(directory/'build_target.json',{'target':target,'sdk_identity':sdk_identity})
        finally: probe.close()
        task=task.model_copy(update={'user_prompt':task.user_prompt+'\nBuild target: '+target['build_profile']+' API '+target['api_version']+'. Retrieval examples are Momentum references; selected SDK headers are authoritative.'})
        inference=validate_inference(config.get('inference') or configured_inference())
        readiness=check_ready(inference)
        save(directory/'worker_inference_readiness.json',readiness)
        if not readiness['ready']: raise RuntimeError(readiness['error'])
        if (directory/'cancel').exists():
            save(directory/'status.json',{'state':'stopped','pid':os.getpid()});return
        model=JournalAdapter(inference['base_url'],inference['model_id'],api_key=api_key(inference),qwen=inference['qwen'],timeout=650);model.directory=directory
        event(directory,'Planning application structure')
        plan=model.generate_turn(ModelTurnRequest(messages=[ConversationMessage(role=Role.SYSTEM,content='Write a concise implementation plan for a Flipper C application. No code or tools. Identify required SDK APIs, event semantics, resource cleanup and tests. At most 350 words.'),ConversationMessage(role=Role.USER,content=task.user_prompt)],max_output_tokens=768))
        save(directory/'plan.json',plan.model_dump(mode='json'))
        if (directory/'cancel').exists():
            save(directory/'status.json',{'state':'stopped','pid':os.getpid()});return
        if plan.termination_reason==TerminationReason.PROVIDER_ERROR: raise RuntimeError('Planning endpoint failed: '+str(plan.error_detail))
        if plan.termination_reason!=TerminationReason.COMPLETE or plan.tool_calls:
            raise RuntimeError('Planning endpoint returned an incomplete or invalid plan: '+plan.termination_reason.value)
        task=task.model_copy(update={'user_prompt':task.user_prompt+'\nAdvisory implementation plan (verify API names against SDK):\n'+plan.assistant_text[:6000]})
        frontier=None
        if config.get('frontier',False):
            from flipperdev.harness.codex_subscription import CodexSubscriptionAdapter
            frontier=CodexSubscriptionAdapter(executable=os.environ.get('FLIPPER_CODEX_BIN'))
        factory=partial(ProgressExecutor,app_id='studio_'+config['id'][:12],behavior_suite=suite,evidence_dir=evidence,frontier=frontier,expected_sdk_identity=sdk_identity,build_profile=target['build_profile'],ufbt_state_dir=Path(target['sdk_state_dir']))
        agent=FlipperCodingAgent(model,budget=AgentBudgetConfig(max_iterations=12,max_total_tokens=128000),executor_factory=factory,enable_rag=True,use_dense_rag=False,should_stop=lambda:(directory/'cancel').exists())
        result=agent.run_task(task,workspace,evidence)
        save(directory/'result.json',result.model_dump(mode='json'))
        if result.verified_success:
            artifacts=[]
            for item in result.final_verification.fap_artifacts:
                source=Path(item.get('absolute_path') or item['path']).resolve()
                if not source.is_relative_to(directory.resolve()) or hashlib.sha256(source.read_bytes()).hexdigest()!=item['sha256']:
                    raise ValueError('Artifact path or hash mismatch')
                download=workspace/'dist'/source.name;download.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,download)
                artifacts.append({'path':str(download.relative_to(directory)),'sha256':item['sha256'],'build_target':selected_target,'sdk_identity':sdk_identity,'target':require_artifact_profile(source.read_bytes(),selected_target['build_profile'])})
            save(directory/'artifacts.json',artifacts)
        state='passed' if result.verified_success else 'stopped'
        event(directory,'Run '+state+'; behavior '+('tested against gauge contract' if suite else 'not tested'))
        save(directory/'status.json',{'state':state,'pid':os.getpid(),'behavior_tested':bool(suite),'verified_success':result.verified_success})
        hardware_config = config.get('hardware_verification')
        if result.verified_success and hardware_config:
            from .verification import prepare_request, launch_verification, run as run_verification
            from .repair import validate_policy
            if hardware_config.get('confirm_hardware') is not True:
                raise ValueError('Automatic hardware execution requires explicit authorization')
            if (directory/'cancel').exists():
                save(directory/'status.json',{'state':'stopped','pid':os.getpid()});return
            frozen_baseline = Path(hardware_config['baseline_path'])
            if hardware_config.get('baseline_sha256') and hashlib.sha256(frozen_baseline.read_bytes()).hexdigest() != hardware_config['baseline_sha256']:
                raise ValueError('Submitted immutable hardware baseline changed')
            prepare_request(directory, {'baseline_path': hardware_config['baseline_path'],
                'repair_policy': validate_policy(hardware_config.get('repair_policy'))})
            launch_verification(directory, {'confirm_hardware': True})
            run_verification(directory)
    except Exception as exc:
        event(directory,type(exc).__name__+': '+str(exc))
        save(directory/'status.json',{'state':'error','error':str(exc),'pid':os.getpid()})

def main():
    p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args();run(Path(a.directory))
if __name__=='__main__':main()
