import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from flipperdev.harness.behavior import BehaviorSuite, run_behavior
from flipperdev.harness.build_workflow import BuildWorkflowExecutor, FrontierBudget
from flipperdev.harness.model_contract import DeterministicReplayAdapter, ModelTurnResponse, TerminationReason, NormalizedToolCall, ModelTurnRequest, ConversationMessage, Role
from flipperdev.harness.agent_loop import CodingTaskSpec
from flipperdev.harness.chat_endpoint import ChatEndpointAdapter

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def executor(tmp_path):
    driver = ROOT / 'examples/build_workflow/check_length.py'
    suite = BehaviorSuite(driver=driver, sha256=hashlib.sha256(driver.read_bytes()).hexdigest(), required_checks=['length_boundaries'])
    ex = BuildWorkflowExecutor(tmp_path/'workspace', behavior_suite=suite, evidence_dir=tmp_path/'evidence', enable_rag=False, use_dense_rag=False)
    # Unit tests do not depend on a downloaded SDK.
    ex.sdk_identity = lambda: {'revision': 'pinned-test-sdk'}
    yield ex
    ex.close()

def test_real_compiled_behavior_and_cache_invalidation(executor):
    ex = executor
    ex.sandbox.write_file('logic.c', '#include <stddef.h>\nsize_t label_length(const char* s){size_t n=0;while(s[n])n++;return n;}')
    assert ex.verify_behavior()['passed']
    assert ex.verify_behavior()['cached']
    ex.sandbox.write_file('logic.c', '#include <stddef.h>\nsize_t label_length(const char* s){(void)s;return 22;}')
    result = ex.verify_behavior()
    assert not result['passed'] and not result['cached']

@pytest.mark.parametrize('report', [{'passed': True, 'checks': []}, {'passed': True,'checks':[{'name':'other','passed':True}]}, {'passed':True,'checks':[{'name':'length_boundaries','passed':'true'}]}, []])
def test_invalid_oracle_cannot_approve(executor, tmp_path, report):
    driver=tmp_path/'driver.py'
    driver.write_text('print('+repr(json.dumps(report))+')')
    suite=BehaviorSuite(driver=driver,sha256=hashlib.sha256(driver.read_bytes()).hexdigest(),required_checks=['length_boundaries'])
    assert not run_behavior(executor,suite)['passed']

def test_fixture_identity_and_workspace_restriction(executor):
    ex=executor
    path=ex.sandbox.workspace_root/'fixture.py';path.write_text('print(1)')
    suite=BehaviorSuite(driver=path,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),required_checks=['x'])
    with pytest.raises(ValueError,match='outside'): suite.validate_location(ex.sandbox.workspace_root)
    with pytest.raises(ValueError,match='identity'): ex.behavior_suite.model_copy(update={'sha256':'0'*64}).validate_location(ex.sandbox.workspace_root)

def test_stale_build_and_guarded_writes(executor, tmp_path):
    ex=executor
    ex.sandbox.write_file('main.c','before')
    artifact = tmp_path / '.workspace.flipperdev/artifacts/test/dist/demo.fap'
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b'fixture')
    ex.last_build_result={'success':True,'source_snapshot':ex._copy_build_inputs(tmp_path/'copy'),
                         'sdk_identity':ex.sdk_identity(), 'sdk_identity_unchanged': True,
                         'fap_artifacts': [{'path': str(artifact), 'rel_path': 'dist/demo.fap',
                                            'sha256': hashlib.sha256(b'fixture').hexdigest()}]}
    assert ex.build_is_current()
    result=ex.execute_tool_call(NormalizedToolCall(call_id='x',tool_name='write_file',arguments={'rel_path':'main.c','content':'after'}))
    assert not result.tool_result.success
    ex.sandbox.write_file('main.c','changed')
    assert not ex.build_is_current()

def test_frontier_is_advisory_and_bounded(executor):
    ex=executor
    adapter=DeterministicReplayAdapter([ModelTurnResponse(provider_name='replay',model_id='specialist',assistant_text='Check the terminating null byte.',termination_reason=TerminationReason.COMPLETE)])
    ex.frontier=adapter
    ex.frontier_budget=FrontierBudget(max_calls=1)
    task=CodingTaskSpec(task_id='x',title='x',task_kind='repair',user_prompt='Fix string length')
    assert ex.request_frontier_help(task,'Wrong boundary result')['available']
    assert not ex.request_frontier_help(task,'Try again')['available']
    assert ex.last_build_result is None
    assert ex.frontier_calls == 1

def test_qwen_endpoint_normalizes_hash_argument(monkeypatch):
    captured={}
    class Response:
        def __enter__(self): return self
        def __exit__(self,*a): pass
        def read(self,*a): return json.dumps({'choices':[{'message':{'tool_calls':[{'id':'1','function':{'name':'patch_file','arguments':json.dumps({'expected_sha256':'a'*64})}}]},'finish_reason':'tool_calls'}]}).encode()
    def send(req,timeout): captured.update(json.loads(req.data));return Response()
    monkeypatch.setattr('flipperdev.harness.chat_endpoint.open_endpoint',send)
    result=ChatEndpointAdapter('https://example.invalid/v1','tuned',qwen=True).generate_turn(ModelTurnRequest(messages=[ConversationMessage(role=Role.USER,content='fix')]))
    assert result.tool_calls[0].arguments['expected_sha256']=='a'*64
    assert captured['chat_template_kwargs']=={'enable_thinking':False}

@pytest.mark.ufbt
def test_full_loop_real_sdk(tmp_path):
    from functools import partial
    from flipperdev.harness.agent_loop import FlipperCodingAgent
    if not (ROOT/'.ufbt/current/sdk_headers/f7_sdk/furi/furi.h').exists():
        pytest.skip('Pinned SDK not installed')
    task=CodingTaskSpec.model_validate_json((ROOT/'examples/build_workflow/task.json').read_text()).model_copy(update={'require_behavior':True})
    raw=json.loads((ROOT/'examples/build_workflow/suite.json').read_text())
    raw['driver']=ROOT/'examples/build_workflow'/raw['driver']
    suite=BehaviorSuite.model_validate(raw)
    def turn(name,args):
        return ModelTurnResponse(provider_name='replay',model_id='test',termination_reason=TerminationReason.TOOL_CALL,tool_calls=[NormalizedToolCall(call_id=name,tool_name=name,arguments=args)])
    adapter=DeterministicReplayAdapter([
        turn('scaffold_application',{'app_id':'length_demo','name':'Length demo'}),
        turn('write_file',{'rel_path':'logic.c','content':'#include <stddef.h>\nsize_t label_length(const char* s){size_t n=0;while(s[n])n++;return n;}'}),
        turn('compile_with_ufbt',{}),
        ModelTurnResponse(provider_name='replay',model_id='test',termination_reason=TerminationReason.COMPLETE,assistant_text='Build ready for host verification.'),
    ])
    factory=partial(BuildWorkflowExecutor,behavior_suite=suite,evidence_dir=tmp_path/'evidence')
    result=FlipperCodingAgent(adapter,executor_factory=factory,enable_rag=False,use_dense_rag=False).run_task(task,tmp_path/'workspace',tmp_path/'evidence')
    assert result.verified_success, result.model_dump_json(indent=2)
    assert result.final_verification.behavioral_verification['passed']
    assert result.final_verification.device_verification == 'not_run'
    assert (tmp_path/'evidence/sdk_context.json').exists()

@pytest.mark.ufbt
def test_repeated_behavior_failure_escalates_and_repairs(tmp_path):
    from functools import partial
    from flipperdev.harness.agent_loop import FlipperCodingAgent, AgentBudgetConfig
    if not (ROOT/'.ufbt/current/sdk_headers/f7_sdk/furi/furi.h').exists():
        pytest.skip('Pinned SDK not installed')
    task=CodingTaskSpec.model_validate_json((ROOT/'examples/build_workflow/task.json').read_text()).model_copy(update={'require_behavior':True})
    raw=json.loads((ROOT/'examples/build_workflow/suite.json').read_text());raw['driver']=ROOT/'examples/build_workflow'/raw['driver']
    suite=BehaviorSuite.model_validate(raw)
    wrong='#include <stddef.h>\nsize_t label_length(const char* s){(void)s;return 22;}'
    correct='#include <stddef.h>\nsize_t label_length(const char* s){size_t n=0;while(s[n])n++;return n;}'
    def turn(name,args,ident):
        return ModelTurnResponse(provider_name='replay',model_id='test',termination_reason=TerminationReason.TOOL_CALL,tool_calls=[NormalizedToolCall(call_id=ident,tool_name=name,arguments=args)])
    done=ModelTurnResponse(provider_name='replay',model_id='test',termination_reason=TerminationReason.COMPLETE,assistant_text='Complete.')
    primary=DeterministicReplayAdapter([
        turn('scaffold_application',{'app_id':'length_demo','name':'Length'},'scaffold'),
        turn('write_file',{'rel_path':'logic.c','content':wrong},'write'),
        turn('compile_with_ufbt',{},'build1'),done,done,done,done,
        turn('patch_file',{'rel_path':'logic.c','expected_sha256':hashlib.sha256(wrong.encode()).hexdigest(),'old_text':wrong,'new_text':correct},'repair'),
        turn('compile_with_ufbt',{},'build2'),done,
    ])
    specialist=DeterministicReplayAdapter([done.model_copy(update={'assistant_text':'The constant result ignores the input. Count bytes until the null terminator and retest boundaries.'})])
    factory=partial(BuildWorkflowExecutor,behavior_suite=suite,evidence_dir=tmp_path/'evidence',frontier=specialist)
    result=FlipperCodingAgent(primary,budget=AgentBudgetConfig(max_iterations=15),executor_factory=factory,enable_rag=False,use_dense_rag=False).run_task(task,tmp_path/'workspace',tmp_path/'evidence')
    assert result.verified_success, result.model_dump_json(indent=2)
    assert result.frontier_calls == 1
    assert specialist.recorded_requests[0].tools == []
    assert 'length_boundaries' in specialist.recorded_requests[0].messages[-1].content
    assert any('FRONTIER ADVISORY' in m.content for r in primary.recorded_requests for m in r.messages)


def test_workflow_write_tool_describes_guarded_edit_contract(executor):
    spec=next(s for s in executor.get_tool_specs(False) if s.name=='write_file')
    assert 'NEW file only' in spec.description
    assert 'patch_file' in spec.description


def test_cloud_http_error_preserves_diagnostic_status(monkeypatch):
    import io,urllib.error
    def fail(*args,**kwargs):raise urllib.error.HTTPError('https://example.invalid',503,'unavailable',{},io.BytesIO(b'{"error":"worker stopped"}'))
    monkeypatch.setattr('flipperdev.harness.chat_endpoint.open_endpoint',fail)
    response=ChatEndpointAdapter('https://example.invalid/v1','tuned').generate_turn(ModelTurnRequest(messages=[]))
    assert response.termination_reason==TerminationReason.PROVIDER_ERROR
    assert response.error_detail == 'HTTP 503'
    assert 'worker stopped' not in response.model_dump_json()


def test_draw_oracle_rejects_unprotected_read_after_unlock(tmp_path):
    raw=json.loads((ROOT/'examples/build_workflow/gauge/draw_suite.json').read_text())
    raw['driver']=ROOT/'examples/build_workflow/gauge'/raw['driver']
    suite=BehaviorSuite.model_validate(raw)
    ex=BuildWorkflowExecutor(tmp_path/'workspace',behavior_suite=suite,evidence_dir=tmp_path/'evidence',enable_rag=False,use_dense_rag=False)
    ex.sdk_identity=lambda:{'revision':'test-sdk'}
    source='''#include <furi.h>
typedef struct {int value; FuriMutex* mutex; ViewPort* viewport;} GaugeApp;
static int gauge_process_event(GaugeApp*a,const InputEvent*e){
 if(e->key==InputKeyBack&&e->type==InputTypeShort)return 1;
 bool reset=e->key==InputKeyOk&&e->type==InputTypeLong;
 int delta=e->type==InputTypeShort?(e->key==InputKeyUp?5:e->key==InputKeyDown?-5:0):0;
 if(!reset&&!delta)return 0;
 if(furi_mutex_acquire(a->mutex,0)!=FuriStatusOk)return 0;
 int v=reset?50:a->value+delta;a->value=v<0?0:v>100?100:v;
 furi_mutex_release(a->mutex);view_port_update(a->viewport);return 0;
}
static void gauge_draw(Canvas*c,void*ctx){
 GaugeApp*a=ctx;if(furi_mutex_acquire(a->mutex,0)!=FuriStatusOk)return;
 int value=a->value;furi_mutex_release(a->mutex);
 char text[16];snprintf(text,sizeof(text),"%d",value);
 canvas_draw_str_aligned(c,64,20,AlignCenter,AlignCenter,text);
 canvas_draw_box(c,10,52,108*value/100,4);
}
'''
    try:
        ex.sandbox.write_file('main.c',source)
        assert ex.verify_behavior()['passed']
        ex.sandbox.write_file('main.c',source.replace('108*value/100','108*a->value/100'))
        bad=ex.verify_behavior()
        assert not bad['passed']
        checks={c['name']:c['passed'] for c in bad['report']['checks']}
        assert checks=={'event_semantics':True,'mutex_timeout':True,'draw_snapshot_consistency':False}
    finally:ex.close()
