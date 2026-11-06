import importlib.util
import json
from pathlib import Path
import pytest
from flipperdev.harness.model_contract import ModelTurnResponse, NormalizedToolCall, TerminationReason
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('comparison',ROOT/'tools/cloud_workflow/comparison.py');comparison=importlib.util.module_from_spec(spec);spec.loader.exec_module(comparison)


def test_compaction_keeps_declarations_and_diagnostics():
    payload={'query':'mutex','hit_count':1,'hits':[{'primary_symbol':'mutex','signature':'int mutex(void);','untrusted_content':'exact declaration and contract','location_ref':'file.h:10','git_commit':'pin','implementation_refs':['large metadata'],'export_status':'exported'}]}
    out=comparison.compact_output('search_api_symbols',payload)
    assert out['hits'][0]['untrusted_content']==payload['hits'][0]['untrusted_content']
    assert out['hits'][0]['signature']=='int mutex(void);'
    assert 'implementation_refs' not in out['hits'][0]
    build={'build':{'success':False,'diagnostics':[{'message':'real failure'}],'compiler_output_tail':'error','sdk_identity':{'bulky':'metadata'}},'resource_diagnostics_summary':{'passed':False}}
    assert comparison.compact_output('compile_with_ufbt',build)['build']['diagnostics']==build['build']['diagnostics']
    read={'content':'important source','sha256':'hash'}
    assert comparison.compact_output('read_file',read)==read


def test_arms_change_one_design_choice_at_a_time():
    arms=comparison.ARMS
    for first,second,changed in [('A_legacy','B_grounded','legacy'),('B_grounded','C_fixed_packet','fixed'),('B_grounded','D_compact','compact'),('D_compact','E_simple_prompt','simple')]:
        assert [k for k in arms[first] if arms[first][k]!=arms[second][k]]==[changed]


@pytest.mark.skipif(not (ROOT/'.ufbt/current/sdk_headers/f7_sdk/furi/furi.h').exists(),reason='Pinned SDK required')
@pytest.mark.ufbt
def test_comparison_executor_accepts_verified_gui_control(tmp_path,monkeypatch):
    comparison.prepare(tmp_path)
    calls=[('write_file',{'rel_path':'application.fam','content':(ROOT/'docs/evidence/gui_gauge_application.fam').read_text()}),('write_file',{'rel_path':'main.c','content':(ROOT/'docs/evidence/gui_gauge_after_astra.c').read_text()}),('compile_with_ufbt',{}),('run_behavior_tests',{})]
    responses=[ModelTurnResponse(provider_name='replay',model_id='control',termination_reason=TerminationReason.TOOL_CALL,tool_calls=[NormalizedToolCall(call_id=str(i),tool_name=name,arguments=args)]) for i,(name,args) in enumerate(calls)]
    responses.append(ModelTurnResponse(provider_name='replay',model_id='control',termination_reason=TerminationReason.COMPLETE,assistant_text='Complete'))
    monkeypatch.setattr(comparison.LoggedAdapter,'generate_turn',lambda self,request:responses.pop(0))
    protocol=json.loads((tmp_path/'protocol.json').read_text());comparison.run_one(tmp_path,'C_fixed_packet',1,protocol)
    result=json.loads((tmp_path/'runs/C_fixed_packet_1/result.json').read_text())
    assert result['verified_success'] and result['frontier_calls']==0


def test_draw_oracle_accepts_other_width_and_rejects_race(tmp_path):
    spec=importlib.util.spec_from_file_location('draw_v3',ROOT/'examples/build_workflow/gauge/check_draw_snapshot_v3.py')
    driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
    for name,filename,expected in [('correct','gui_gauge_after_astra.c',0),('race','gui_gauge_before_astra.c',1)]:
        source=tmp_path/(name+'.c');source.write_text((ROOT/'docs/evidence'/filename).read_text().replace('108','46').replace('canvas_clear(canvas);', 'canvas_clear(canvas); UNUSED(canvas_width(canvas)); UNUSED(canvas_height(canvas));'))
        result=driver.run(source,tmp_path/name)
        assert result['compile_returncode']==0,result['compile_stderr']
        assert result['runs'][2]['returncode']==expected


@pytest.mark.parametrize('driver_name', [
    'check_gauge.py', 'check_draw_snapshot.py', 'check_draw_snapshot_v2.py',
    'check_draw_snapshot_v3.py', 'check_draw_snapshot_v4.py',
])
@pytest.mark.parametrize('platform,linker_flag', [
    ('darwin', '-Wl,-dead_strip'), ('linux', '-Wl,--gc-sections'),
])
def test_gauge_oracles_select_host_linker_flag(tmp_path, monkeypatch, driver_name, platform, linker_flag):
    from types import SimpleNamespace

    spec=importlib.util.spec_from_file_location('gauge_driver',ROOT/'examples/build_workflow/gauge'/driver_name)
    driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
    monkeypatch.setattr(driver.sys, 'platform', platform)
    commands=[]
    def compile_command(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=1, stderr='fixture compile failure')
    monkeypatch.setattr(driver.subprocess, 'run', compile_command)
    source=tmp_path/'main.c';source.write_text('/* compile command fixture */')
    result=driver.run(source,tmp_path/'output')
    assert result['compile_returncode']==1
    assert len(commands)==1
    assert [flag for flag in commands[0] if flag.startswith('-Wl,')]==[linker_flag]
