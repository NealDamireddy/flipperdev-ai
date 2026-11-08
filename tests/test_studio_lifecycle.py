"""Durable HTTP job observation and downloads require no live model or device."""
import io
import json
import threading
import urllib.request
import urllib.error
import zipfile
from http.server import ThreadingHTTPServer
import pytest
from flipperdev.studio import server
from flipperdev.studio.state import save


@pytest.fixture
def studio(tmp_path):
    http=ThreadingHTTPServer(('127.0.0.1',0),server.make_handler(tmp_path,'token'))
    threading.Thread(target=http.serve_forever,daemon=True).start()
    yield tmp_path,f'http://127.0.0.1:{http.server_port}'
    http.shutdown();http.server_close()


def seed(root):
    directory=root/'runs'/('a'*32)
    save(directory/'config.json',{'id':'a'*32,'prompt':'Never block in input callbacks','title':'Test'})
    save(directory/'status.json',{'state':'passed','verified_success':True})
    (directory/'workspace').mkdir()
    (directory/'workspace/main.c').write_text('int main() {return 0;}')
    return directory


def get(url):
    with urllib.request.urlopen(url) as response:return response.read()


def test_disconnected_clients_recover_saved_history_and_source_archive(studio):
    root,base=studio;directory=seed(root)
    (directory/'events.jsonl').write_text('{"time":1,"message":"Compiled"}\n')
    first=json.loads(get(base+'/api/state'))
    # A separate connection observes the same durable run and events.
    assert json.loads(get(base+'/api/state'))['runs']==first['runs']
    events=json.loads(get(base+'/api/events?id='+('a'*32)))
    assert events['events'][0]['message']=='Compiled'
    assert json.loads(get(base+'/api/events?id='+('a'*32)+'&cursor='+str(events['cursor'])))['events']==[]
    archive=zipfile.ZipFile(io.BytesIO(get(base+'/api/source-archive?id='+('a'*32))))
    assert archive.read('main.c')==b'int main() {return 0;}'
    report=json.loads(archive.read('studio-run-report.json'))
    assert report['verification_level']=='Compilation verified'
    assert report['functionally_verified'] is False


def test_hardware_pass_with_unverified_requirements_remains_partial(studio):
    root,base=studio;directory=seed(root)
    save(directory/'verification/status.json',{'state':'PASS','overall_pass':True,'hardware_test':'PASS','full_request_verification':'NOT_ESTABLISHED'})
    report=json.loads(get(base+'/api/report?id='+('a'*32)))
    assert report['verification_level']=='Partially verified'
    assert report['hardware_tested'] and not report['functionally_verified']
    save(directory/'verification/status.json',{'state':'FAIL','overall_pass':False,'hardware_test':'FAIL'})
    assert json.loads(get(base+'/api/report?id='+('a'*32)))['verification_level']=='Failed'


def test_archive_excludes_external_symlinks_and_cancel_is_durable(studio,tmp_path):
    root,base=studio;directory=seed(root)
    secret=root/'secret.c';secret.write_text('private')
    (directory/'workspace/leak.c').symlink_to(secret)
    archive=zipfile.ZipFile(io.BytesIO(get(base+'/api/source-archive?id='+('a'*32))))
    assert 'leak.c' not in archive.namelist()
    request=urllib.request.Request(base+'/api/run/stop',data=json.dumps({'id':'a'*32}).encode(),headers={'X-Studio-Token':'token'})
    with urllib.request.urlopen(request) as response:assert json.load(response)['ok']
    assert (directory/'cancel').exists()


def test_dead_worker_is_interrupted_and_hash_mismatch_blocks_download(studio,monkeypatch):
    root,base=studio;directory=seed(root)
    save(directory/'status.json',{'state':'running','pid':123,'verified_success':False})
    save(directory/'worker_pid.json',{'pid':456})
    monkeypatch.setattr(server,'alive',lambda pid:pid==123)
    assert json.loads(get(base+'/api/state'))['runs'][0]['state']=='interrupted'
    save(directory/'status.json',{'state':'passed','verified_success':True})
    (directory/'workspace/app.fap').write_bytes(b'changed')
    save(directory/'artifacts.json',[{'path':'workspace/app.fap','sha256':'0'*64}])
    with pytest.raises(urllib.error.HTTPError) as exc:get(base+'/api/download?id='+('a'*32)+'&path=workspace/app.fap')
    assert exc.value.code==400


def test_automatic_hardware_submission_freezes_baseline_and_launches_only_worker(studio,monkeypatch):
    root,base=studio
    target={'build_profile':'official-1.5.1'}
    monkeypatch.setattr(server,'configured_target',lambda profile='momentum':target)
    monkeypatch.setattr(server,'configured_inference',lambda:{'model_id':'tuned','base_url':'http://localhost:8766/v1'})
    monkeypatch.setattr(server,'check_ready',lambda config:{'ready':True})
    launched=[]
    monkeypatch.setattr(server,'launch',lambda module,directory:launched.append((module,directory)))
    baseline=root/'trusted.json';baseline.write_text('{"version":1,"app":{"remote":"/ext/apps/test.fap"}}')
    body={'prompt':'Draw a counter','build_profile':'official-1.5.1','hardware_verification':{'baseline_path':str(baseline),'confirm_hardware':True,'repair_policy':{'max_repairs':1}}}
    request=urllib.request.Request(base+'/api/run/start',data=json.dumps(body).encode(),headers={'X-Studio-Token':'token'})
    with urllib.request.urlopen(request) as response:assert json.load(response)['ok']
    assert len(launched)==1 and launched[0][0]=='flipperdev.studio.worker'
    directory=launched[0][1];config=json.loads((directory/'config.json').read_text())
    baseline.write_text('{"modified":true}')
    frozen=json.loads(open(config['hardware_verification']['baseline_path']).read())
    assert frozen['version']==1
    assert config['hardware_verification']['repair_policy']['max_repairs']==1
    assert config['frontier'] is False


def test_launch_error_persists_failed_job(studio,monkeypatch):
    root,base=studio
    monkeypatch.setattr(server,'configured_target',lambda profile='momentum':{'build_profile':'momentum'})
    monkeypatch.setattr(server,'check_ready',lambda config:{'ready':True})
    def failed(*args):raise OSError('worker unavailable')
    monkeypatch.setattr(server,'launch',failed)
    request=urllib.request.Request(base+'/api/run/start',data=b'{"prompt":"Draw a counter"}',headers={'X-Studio-Token':'token'})
    with pytest.raises(urllib.error.HTTPError):urllib.request.urlopen(request)
    runs=json.loads(get(base+'/api/state'))['runs']
    assert len(runs)==1 and runs[0]['state']=='error'
    assert 'worker unavailable' in runs[0]['error']


def test_repaired_source_and_artifact_download_use_final_revision(studio):
    import hashlib
    root,base=studio;directory=seed(root)
    workspace=directory/'verification/repairs/0001/workspace'
    workspace.mkdir(parents=True)
    (workspace/'main.c').write_text('/* repaired callback */')
    artifact=workspace/'dist/app.fap';artifact.parent.mkdir();artifact.write_bytes(b'repaired-fap')
    digest=hashlib.sha256(artifact.read_bytes()).hexdigest()
    save(directory/'artifacts.json',[{'path':str(artifact.relative_to(directory)),'sha256':digest}])
    save(directory/'latest-result.json',{'revision':'repair-1'})
    save(directory/'verification/repair-report.json',{'latest_source_directory':str(workspace)})
    save(directory/'verification/status.json',{'state':'HARDWARE_PASS','overall_pass':True,'artifact_sha256':digest,'full_request_verification':'NOT_ESTABLISHED'})
    detail=json.loads(get(base+'/api/run?id='+('a'*32)))
    assert detail['files']['main.c']=='/* repaired callback */'
    assert detail['result']['revision']=='repair-1'
    assert detail['report']['verification_level']=='Partially verified'
    assert detail['report']['hardware_tested'] is True
    assert get(base+'/api/download?id='+('a'*32)+'&path='+str(artifact.relative_to(directory)))==b'repaired-fap'
    archive=zipfile.ZipFile(io.BytesIO(get(base+'/api/source-archive?id='+('a'*32))))
    assert archive.read('main.c')==b'/* repaired callback */'


def test_event_stream_reconnect_uses_durable_cursor(studio):
    root,base=studio;directory=seed(root)
    first=b'{"time":1,"message":"Build"}\n'
    (directory/'events.jsonl').write_bytes(first+b'{"time":2,"message":"Hardware"}\n')
    request=urllib.request.Request(base+'/api/event-stream?id='+('a'*32),headers={'Last-Event-ID':str(len(first))})
    with urllib.request.urlopen(request) as response:
        assert response.headers['Content-Type']=='text/event-stream'
        assert response.readline().startswith(b'id: ')
        data=response.readline().decode()
        assert 'Hardware' in data and 'Build' not in data
    assert (directory/'status.json').exists()


@pytest.mark.parametrize('hardware_state,expected',[('BUDGET_EXHAUSTED','Failed'),('CANCELLED','Stopped'),('NEEDS_OPERATOR','Needs operator')])
def test_incomplete_hardware_terminal_states_do_not_hide_behind_compilation(tmp_path,hardware_state,expected):
    directory=seed(tmp_path)
    save(directory/'verification/status.json',{'state':hardware_state,'overall_pass':False})
    report=server.run_report(directory)
    assert report['verification_level']==expected
    assert report['compilation_verified'] and not report['functionally_verified']


def test_stopped_compiler_failure_differs_from_user_cancellation(tmp_path):
    directory=seed(tmp_path)
    save(directory/'status.json',{'state':'stopped','verified_success':False})
    assert server.run_report(directory)['verification_level']=='Failed'
    (directory/'cancel').touch()
    assert server.run_report(directory)['verification_level']=='Stopped'


def test_latest_repair_compiler_diagnostics_retain_original_logs(studio):
    root,base=studio;directory=seed(root)
    original=directory/'evidence/logs';original.mkdir(parents=True)
    (original/'build-1.txt').write_text('Original compiler warning')
    workspace=directory/'verification/repairs/0001/workspace';workspace.mkdir(parents=True)
    latest=workspace.parent/'evidence/logs';latest.mkdir(parents=True)
    (latest/'build-1.txt').write_text('Repaired compiler succeeded')
    save(directory/'latest-result.json',{'revision':'repair-1'})
    save(directory/'verification/repair-report.json',{'latest_source_directory':str(workspace)})
    detail=json.loads(get(base+'/api/run?id='+('a'*32)))
    assert detail['logs']=={'original/build-1.txt':'Original compiler warning','latest repair/build-1.txt':'Repaired compiler succeeded'}


def test_event_stream_out_of_range_cursor_is_http_error_before_stream_headers(studio):
    root,base=studio;directory=seed(root)
    (directory/'events.jsonl').write_text('{"message":"Build"}\n')
    request=urllib.request.Request(base+'/api/event-stream?id='+('a'*32),headers={'Last-Event-ID':'99999'})
    with pytest.raises(urllib.error.HTTPError) as exc:urllib.request.urlopen(request)
    assert exc.value.code==400
    assert exc.value.headers['Content-Type']=='application/json'
    assert 'exceeds log' in json.load(exc.value)['error']
