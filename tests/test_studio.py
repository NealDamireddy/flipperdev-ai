import json
import os
from pathlib import Path
import threading
import urllib.request
import urllib.error
import pytest
from http.server import ThreadingHTTPServer
from flipperdev.studio.server import make_handler
from flipperdev.studio.cloud import runtime_for_cap
from flipperdev.studio.state import save, identifier
from flipperdev.studio import worker
from flipperdev.harness.model_contract import ModelTurnResponse, NormalizedToolCall, TerminationReason

ROOT=Path(__file__).resolve().parents[1]

def test_cap_and_identifiers():
    for cap in (4,5,20):
        runtime=runtime_for_cap(cap,5.8355)
        assert runtime*5.8355/3600 < cap-.5
        assert 600<=runtime<=5400
    for cap in (0,21,float('nan')):
        with pytest.raises(ValueError):runtime_for_cap(cap,6)
    with pytest.raises(ValueError):identifier('../../etc')

def test_browser_api_token_and_path_guards(tmp_path):
    server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(tmp_path,'test-token'));thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    base=f'http://127.0.0.1:{server.server_port}'
    try:
        with urllib.request.urlopen(base+'/api/state') as r: assert json.load(r)['token']=='test-token'
        with urllib.request.urlopen(base) as r: assert b'Flipper Studio' in r.read()
        with pytest.raises(urllib.error.HTTPError) as e: urllib.request.urlopen(urllib.request.Request(base+'/api/cloud/start',data=b'{"cap":5}'))
        assert e.value.code==403
        request=urllib.request.Request(base+'/api/run/start',data=b'{"prompt":"hello"}',headers={'X-Studio-Token':'test-token'})
        with pytest.raises(urllib.error.HTTPError) as e:urllib.request.urlopen(request)
        assert e.value.code==400
        with pytest.raises(urllib.error.HTTPError):urllib.request.urlopen(base+'/api/run?id=../../etc')
    finally:server.shutdown();server.server_close()

@pytest.mark.skipif(not (ROOT/'.ufbt/current/sdk_headers/f7_sdk/furi/furi.h').exists(),reason='SDK required')
@pytest.mark.ufbt
@pytest.mark.parametrize('build_profile', ['momentum','official-1.5.1'])
def test_studio_worker_builds_replayed_source_and_labels_scope(tmp_path,monkeypatch,build_profile):
    if build_profile == 'official-1.5.1' and not os.environ.get('FLIPPER_OFFICIAL_UFBT_STATE_DIR'):
        pytest.skip('Explicit provisioned Official SDK required')
    from flipperdev.verification.build_profiles import configured_target

    config={'id':'a'*32,'title':'Replay application','prompt':'Create a minimal app that returns immediately.','profile':'custom','frontier':False}
    config['build_target']=configured_target(build_profile)
    save(tmp_path/'config.json',config)
    def generate(self,request):
        if not request.tools:return ModelTurnResponse(provider_name='test',model_id='replay',termination_reason=TerminationReason.COMPLETE,assistant_text='Implement the generated entry point.')
        state=json.loads(request.messages[-1].content.split('\n',1)[1]);old=next(f for f in state['current_files'] if f['rel_path']=='main.c')
        content=old['content']+'\n/* replay-generated source change */\n'
        return ModelTurnResponse(provider_name='test',model_id='replay',termination_reason=TerminationReason.TOOL_CALL,tool_calls=[NormalizedToolCall(call_id='write',tool_name='write_source',arguments={'rel_path':'main.c','expected_sha256':old['sha256'],'content':content})])
    monkeypatch.setattr(worker.JournalAdapter,'generate_turn',generate)
    monkeypatch.setattr(worker,'check_ready',lambda config: {'ready':True,'scope':'replay test'})
    worker.run(tmp_path)
    status=json.loads((tmp_path/'status.json').read_text())
    assert status['verified_success'],(tmp_path/'events.jsonl').read_text()
    assert not status['behavior_tested']
    assert list((tmp_path/'workspace').rglob('*.fap'))
    artifacts=json.loads((tmp_path/'artifacts.json').read_text())
    assert all(a['build_target']==config['build_target'] for a in artifacts)
    assert all(a['target']['api_version']==config['build_target']['api_version'] for a in artifacts)
