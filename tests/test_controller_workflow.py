import hashlib
import json
from functools import partial
from pathlib import Path
import pytest
from flipperdev.harness.agent_loop import AgentBudgetConfig, CodingTaskSpec, FlipperCodingAgent
from flipperdev.harness.behavior import BehaviorSuite
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.model_contract import DeterministicReplayAdapter, ModelTurnResponse, NormalizedToolCall, TerminationReason

ROOT=Path(__file__).resolve().parents[1]
pytestmark=[pytest.mark.ufbt, pytest.mark.skipif(not (ROOT/'.ufbt/current/sdk_headers/f7_sdk/furi/furi.h').exists(),reason='Pinned SDK required')]


def suite_at(folder, name='suite.json'):
    raw=json.loads((folder/name).read_text());raw['driver']=folder/raw['driver'];return BehaviorSuite.model_validate(raw)


def turn(name,args):
    return ModelTurnResponse(provider_name='replay',model_id='test',termination_reason=TerminationReason.TOOL_CALL,tool_calls=[NormalizedToolCall(call_id='call',tool_name=name,arguments=args)])


def test_last_turn_source_edit_builds_and_verifies_without_model_build_call(tmp_path):
    folder=ROOT/'examples/build_workflow/gauge';suite=suite_at(folder,'draw_suite.json')
    task=CodingTaskSpec.model_validate_json((folder/'task.json').read_text()).model_copy(update={'require_behavior':True})
    primary=DeterministicReplayAdapter([]);requests=[]
    def generate(request):
        requests.append(request);state=json.loads(request.messages[-1].content.split('\n',1)[1]);old=next(f for f in state['current_files'] if f['rel_path']=='main.c')
        names={s.name for s in request.tools};assert not names & {'compile_with_ufbt','run_behavior_tests','scaffold_application','write_file','patch_file'}
        return turn('write_source',{'rel_path':'main.c','expected_sha256':old['sha256'],'content':(ROOT/'docs/evidence/gui_gauge_after_astra.c').read_text()})
    primary.generate_turn=generate
    factory=partial(ControllerWorkflowExecutor,app_id='gui_gauge',behavior_suite=suite,evidence_dir=tmp_path/'evidence')
    result=FlipperCodingAgent(primary,budget=AgentBudgetConfig(max_iterations=1),executor_factory=factory,enable_rag=False,use_dense_rag=False).run_task(task,tmp_path/'workspace',tmp_path/'evidence')
    assert result.verified_success,result.model_dump_json(indent=2)
    assert result.iterations_used==1 and result.tool_calls_used==1
    assert (tmp_path/'evidence/logs/build-1-stdout.txt').exists() is False
    assert (tmp_path/'evidence/logs/build-1.txt').read_text()
    events=[json.loads(l) for l in (tmp_path/'evidence/controller.jsonl').read_text().splitlines()]
    assert sum(e['build_ran'] for e in events)==1


def test_repeated_behavior_failure_automatically_escalates_and_context_drops_old_source(tmp_path):
    folder=ROOT/'examples/build_workflow';suite=suite_at(folder)
    task=CodingTaskSpec.model_validate_json((folder/'task.json').read_text()).model_copy(update={'require_behavior':True})
    correct='#include <stddef.h>\nsize_t label_length(const char*s){size_t n=0;while(s[n])n++;return n;}'
    wrong='#include <stddef.h>\nsize_t label_length(const char*s){(void)s;return 22;}'
    code=[wrong,wrong.replace('22','23'),correct];requests=[]
    primary=DeterministicReplayAdapter([])
    def generate(request):
        requests.append(request);state=json.loads(request.messages[-1].content.split('\n',1)[1]);old=next((f for f in state['current_files'] if f['rel_path']=='logic.c'),None)
        if len(requests)==3:
            assert state['frontier_advice']['available']
            assert 'return 22;' not in '\n'.join(m.content for m in request.messages)
            assert 'sdk_header_tree_sha256' not in request.messages[-1].content
        return turn('write_source',{'rel_path':'logic.c','expected_sha256':old['sha256'] if old else None,'content':code.pop(0)})
    primary.generate_turn=generate
    frontier=DeterministicReplayAdapter([ModelTurnResponse(provider_name='replay',model_id='specialist',termination_reason=TerminationReason.COMPLETE,assistant_text='Count bytes until the null terminator; the constant return ignores the input.')])
    factory=partial(ControllerWorkflowExecutor,behavior_suite=suite,evidence_dir=tmp_path/'evidence',frontier=frontier)
    result=FlipperCodingAgent(primary,budget=AgentBudgetConfig(max_iterations=3),executor_factory=factory,enable_rag=False,use_dense_rag=False).run_task(task,tmp_path/'workspace',tmp_path/'evidence')
    assert result.verified_success,result.model_dump_json(indent=2)
    assert result.frontier_calls==1
    assert frontier.recorded_requests[0].tools==[]


def test_controller_rejects_manifest_stale_edits_and_model_owned_builds(tmp_path):
    folder=ROOT/'examples/build_workflow'
    ex=ControllerWorkflowExecutor(tmp_path/'workspace',behavior_suite=suite_at(folder),evidence_dir=tmp_path/'evidence',enable_rag=False,use_dense_rag=False)
    task=CodingTaskSpec.model_validate_json((folder/'task.json').read_text())
    try:
        ex.prepare_context(task);before=ex.sandbox.snapshot_source_hashes()
        for name,args in [('write_source',{'rel_path':'application.fam','content':'bad','expected_sha256':before['application.fam']}),('write_source',{'rel_path':'main.c','content':'bad','expected_sha256':'0'*64}),('compile_with_ufbt',{}),('run_behavior_tests',{}),('read_run_log',{'log_id':'../../secret'})]:
            assert not ex.execute_tool_call(NormalizedToolCall(call_id='bad',tool_name=name,arguments=args)).tool_result.success
        assert before==ex.sandbox.snapshot_source_hashes()
        log=ex.execute_tool_call(NormalizedToolCall(call_id='read-log',tool_name='read_run_log',arguments={'log_id':'setup','max_chars':10}))
        assert log.tool_result.success and len(log.tool_result.output_json['untrusted_content'])==10
        assert log.tool_result.output_json['has_more']
    finally:ex.close()


def test_controller_defers_scaffold_build_and_deduplicates_sdk_evidence(tmp_path):
    folder=ROOT/'examples/build_workflow'
    ex=ControllerWorkflowExecutor(tmp_path/'workspace',behavior_suite=suite_at(folder),evidence_dir=tmp_path/'evidence',enable_rag=False,use_dense_rag=False)
    task=CodingTaskSpec.model_validate_json((folder/'task.json').read_text()).model_copy(update={'require_behavior':True})
    try:
        ex.prepare_context(task)
        ex.controller_verify(task,1)
        assert ex.verification_count==0
        assert ex.latest_verification['build']['status']=='not_run'
        assert ex.latest_verification['compiler_log_id'] is None
        for i in range(2):
            receipt=ex.execute_tool_call(NormalizedToolCall(call_id=str(i),tool_name='read_sdk_header',arguments={'include_path':'furi/core/base.h'}))
            assert receipt.tool_result.success
        state=json.loads(ex.model_messages([])[-1].content.split('\n',1)[1])
        assert len(state['retrieved_evidence'])==1
        assert 'FuriWaitForever' in state['retrieved_evidence'][0]['content']
        assert all('content' not in r['output'] for r in state['recent_tool_results'])
    finally:ex.close()


def test_controller_repair_budget_does_not_allow_extra_build(tmp_path):
    folder=ROOT/'examples/build_workflow'
    task=CodingTaskSpec.model_validate_json((folder/'task.json').read_text()).model_copy(update={'require_behavior':True})
    primary=DeterministicReplayAdapter([turn('write_source',{'rel_path':'logic.c','content':'#include <stddef.h>\nsize_t label_length(const char*s){(void)s;return 22;}','expected_sha256':None})])
    factory=partial(ControllerWorkflowExecutor,behavior_suite=suite_at(folder),evidence_dir=tmp_path/'evidence')
    result=FlipperCodingAgent(primary,budget=AgentBudgetConfig(max_iterations=3,max_repair_iterations=0),executor_factory=factory,enable_rag=False,use_dense_rag=False).run_task(task,tmp_path/'workspace',tmp_path/'evidence')
    assert not result.verified_success
    assert result.stop_reason.value=='MAX_REPAIR_ITERATIONS_REACHED'
    assert result.controller_builds==1 and result.iterations_used==1


def test_gauge_fixture_supports_declared_canvas_color_api(tmp_path):
    folder=ROOT/'examples/build_workflow/gauge'
    ex=ControllerWorkflowExecutor(tmp_path/'workspace',behavior_suite=suite_at(folder,'draw_suite.json'),evidence_dir=tmp_path/'evidence',enable_rag=False,use_dense_rag=False)
    source=(ROOT/'docs/evidence/gui_gauge_after_astra.c').read_text().replace('canvas_clear(canvas);','canvas_set_color(canvas, ColorBlack); canvas_clear(canvas);')
    try:
        ex.sandbox.write_file('main.c',source)
        result=ex.verify_behavior()
        assert result['passed'],result
    finally:ex.close()


def test_source_patch_and_noop_guards(tmp_path):
    ex=ControllerWorkflowExecutor(tmp_path/'workspace',behavior_suite=None,evidence_dir=tmp_path/'evidence',enable_rag=False,use_dense_rag=False)
    task=CodingTaskSpec(task_id='patch_demo',title='Patch demo',task_kind='synthesis',user_prompt='A minimal app')
    try:
        ex.prepare_context(task)
        old=ex.sandbox.read_file('main.c')
        same=ex.execute_tool_call(NormalizedToolCall(call_id='same',tool_name='write_source',arguments={'rel_path':'main.c','content':old['content'],'expected_sha256':old['sha256']}))
        assert not same.tool_result.success
        patch=ex.execute_tool_call(NormalizedToolCall(call_id='patch',tool_name='patch_source',arguments={'rel_path':'main.c','expected_sha256':old['sha256'],'old_text':old['content'],'new_text':old['content']+'\n/* repair */\n'}))
        assert patch.tool_result.success,patch
        assert patch.tool_name=='patch_source'
        assert not ex.verify_behavior()['passed']
        fam=ex.sandbox.read_file('application.fam')
        blocked=ex.execute_tool_call(NormalizedToolCall(call_id='blocked',tool_name='patch_source',arguments={'rel_path':'application.fam','expected_sha256':fam['sha256'],'old_text':fam['content'],'new_text':'bad'}))
        assert not blocked.tool_result.success
    finally:ex.close()


def test_cancelled_response_does_not_apply_source(tmp_path):
    cancelled=[False]
    primary=DeterministicReplayAdapter([])
    def generate(request):
        cancelled[0]=True
        return turn('write_source',{'rel_path':'unexpected.c','content':'bad','expected_sha256':None})
    primary.generate_turn=generate
    task=CodingTaskSpec(task_id='cancel_demo',title='Cancel',task_kind='synthesis',user_prompt='Test cancellation')
    factory=partial(ControllerWorkflowExecutor,behavior_suite=None,evidence_dir=tmp_path/'evidence')
    result=FlipperCodingAgent(primary,executor_factory=factory,enable_rag=False,use_dense_rag=False,should_stop=lambda:cancelled[0]).run_task(task,tmp_path/'workspace',tmp_path/'evidence')
    assert result.stop_reason.value=='USER_CANCELLED'
    assert not (tmp_path/'workspace/unexpected.c').exists()
