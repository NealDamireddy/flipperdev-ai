"""Transport checks do not allocate cloud resources or invoke any model."""
import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('cloud_service',Path(__file__).resolve().parents[1]/'tools/cloud_workflow/service.py')
service=importlib.util.module_from_spec(spec);spec.loader.exec_module(service)


def test_mailbox_writes_are_create_only(monkeypatch):
    seen=[]
    monkeypatch.setattr(service,'api',lambda *args,**kwargs:seen.append((args,kwargs)))
    service.put('evaluation/run/requests/unique.json',{'body':{'model':'flipper-tuned'}})
    assert 'ifGenerationMatch=0' in seen[0][0][0]
    assert seen[0][0][1] == 'POST'
    assert b'flipper-tuned' in seen[0][1]['raw']


def test_missing_object_is_not_a_provider_failure(monkeypatch):
    import urllib.error
    def missing(*args,**kwargs):raise urllib.error.HTTPError('https://storage.googleapis.com',404,'missing',{},None)
    monkeypatch.setattr(service,'api',missing)
    assert service.get('evaluation/run/responses/missing.json') is None


def test_permission_failure_is_not_treated_as_pending(monkeypatch):
    import urllib.error
    def forbidden(*args,**kwargs):raise urllib.error.HTTPError('https://storage.googleapis.com',403,'forbidden',{},None)
    monkeypatch.setattr(service,'api',forbidden)
    with pytest.raises(urllib.error.HTTPError):service.get('evaluation/run/status.json')


def test_gateway_rejects_stopped_worker_without_enqueuing(monkeypatch,tmp_path):
    import json,threading,urllib.request,urllib.error
    from http.server import ThreadingHTTPServer
    ready=threading.Event();servers=[];writes=[]
    def server(address,handler):
        instance=ThreadingHTTPServer(('127.0.0.1',0),handler);servers.append(instance);ready.set();return instance
    monkeypatch.setattr(service,'ThreadingHTTPServer',server)
    monkeypatch.setattr(service,'get',lambda key: {'stopped_unix':123} if key.endswith('/stopped.json') else None)
    monkeypatch.setattr(service,'put',lambda *args:writes.append(args))
    thread=threading.Thread(target=service.gateway,args=('test-prefix',0,tmp_path),daemon=True);thread.start();assert ready.wait(3)
    instance=servers[0]
    try:
        url='http://127.0.0.1:'+str(instance.server_port)
        with urllib.request.urlopen(url+'/health') as response:assert json.load(response)['state']=='stopped'
        request=urllib.request.Request(url+'/v1/chat/completions',data=b'{}',headers={'Content-Type':'application/json'})
        with pytest.raises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
        assert error.value.code==503
        assert not writes
    finally:instance.shutdown();instance.server_close();thread.join(3)


def test_submission_budget_includes_prior_spend(monkeypatch,tmp_path):
    import json,time,sys
    (tmp_path/'fresh_price_check.json').write_text(json.dumps({'observed_unix':time.time(),'hourly_usd':6}))
    monkeypatch.setattr(sys,'argv',['service.py','submit','--prefix','test-prefix','--evidence',str(tmp_path),'--runtime-seconds','1800','--prior-spend-usd','18'])
    with pytest.raises(ValueError,match='Budget'):service.main()
    assert not (tmp_path/'submit_intent.json').exists()


def test_submission_preserves_existing_remote_evidence(monkeypatch,tmp_path):
    import json,time,sys
    (tmp_path/'fresh_price_check.json').write_text(json.dumps({'observed_unix':time.time(),'hourly_usd':6}))
    (tmp_path/'checkpoint_preflight.json').write_text(json.dumps({'sha256':service.EXPECTED,'matches':True}))
    monkeypatch.setattr(sys,'argv',['service.py','submit','--prefix','used-prefix','--evidence',str(tmp_path),'--runtime-seconds','1800','--prior-spend-usd','0'])
    calls=[]
    def read_only(url,method='GET',**kwargs):
        calls.append(method);return {'items':[{'name':'used-prefix/status.json'}]}
    monkeypatch.setattr(service,'api',read_only)
    with pytest.raises(ValueError,match='Remote prefix already used'):service.main()
    assert calls==['GET'] and not (tmp_path/'submit_intent.json').exists()


def test_gateway_recovers_response_after_worker_stopped(monkeypatch,tmp_path):
    import json,threading,urllib.request,urllib.error
    from http.server import ThreadingHTTPServer
    ready=threading.Event();servers=[];writes=[]
    def server(address,handler):
        instance=ThreadingHTTPServer(('127.0.0.1',0),handler);servers.append(instance);ready.set();return instance
    request={'created_unix':1,'body':{}}
    result={'status':200,'body':{'choices':[{'message':{'content':'previously generated'}}]},'elapsed_seconds':10}
    def get(key):
        if key.endswith('/requests/stable.json'):return request
        if key.endswith('/responses/stable.json'):return result
        if key.endswith('/stopped.json'):return {'stopped_unix':2}
        return None
    monkeypatch.setattr(service,'ThreadingHTTPServer',server);monkeypatch.setattr(service,'get',get);monkeypatch.setattr(service,'put',lambda *a:writes.append(a))
    thread=threading.Thread(target=service.gateway,args=('prefix',0,tmp_path),daemon=True);thread.start();assert ready.wait(3)
    instance=servers[0];url='http://127.0.0.1:'+str(instance.server_port)+'/v1/chat/completions'
    try:
        req=urllib.request.Request(url,data=b'{}',headers={'X-Request-ID':'stable','Content-Type':'application/json'})
        with urllib.request.urlopen(req) as response:assert json.load(response)==result['body']
        assert not writes
        assert json.loads((tmp_path/'stable.json').read_text())['recovered']
        mismatch=urllib.request.Request(url,data=b'{"different":true}',headers={'X-Request-ID':'stable','Content-Type':'application/json'})
        with pytest.raises(urllib.error.HTTPError) as error:urllib.request.urlopen(mismatch)
        assert error.value.code==409 and not writes
    finally:instance.shutdown();instance.server_close();thread.join(3)


def test_read_timeout_retries_but_mutation_timeout_does_not(monkeypatch):
    import time
    monkeypatch.setattr(service,'_token','test-only-placeholder')
    monkeypatch.setattr(service,'_token_time',time.time())
    monkeypatch.setattr(service.time,'sleep',lambda seconds:None)
    calls=[]
    class Response:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def read(self):return b'{"ok":true}'
    def send(request,**kwargs):
        calls.append(request.method)
        if len(calls)==1:raise TimeoutError('temporary network stall')
        return Response()
    monkeypatch.setattr(service.urllib.request,'urlopen',send)
    assert service.api('https://example.invalid/status')=={'ok':True}
    assert calls==['GET','GET']
    calls.clear()
    with pytest.raises(TimeoutError):service.api('https://example.invalid/create','POST',{})
    assert calls==['POST']


def test_session_cap_and_cloud_absolute_deadline(monkeypatch,tmp_path):
    import json,time,sys
    now=time.time()
    (tmp_path/'fresh_price_check.json').write_text(json.dumps({'observed_unix':now,'hourly_usd':6}))
    (tmp_path/'checkpoint_preflight.json').write_text(json.dumps({'sha256':service.EXPECTED,'matches':True}))
    argv=['service.py','submit','--prefix','studio-test','--evidence',str(tmp_path),'--runtime-seconds','1800','--prior-spend-usd','0','--compute-cap-usd']
    monkeypatch.setattr(sys,'argv',argv+['2'])
    with pytest.raises(ValueError,match='Budget'):service.main()
    calls=[]
    def api(url,method='GET',body=None):
        calls.append((method,body))
        return {} if method=='GET' else {'name':'projects/test/jobs/1','state':'JOB_STATE_PENDING'}
    monkeypatch.setattr(service,'api',api)
    monkeypatch.setattr(sys,'argv',argv+['5'])
    service.main()
    job=json.loads((tmp_path/'job_spec.json').read_text())
    args=job['jobSpec']['workerPoolSpecs'][0]['containerSpec']['args']
    assert now+1700<float(args[-1])<time.time()+1800
    assert 'float(sys.argv[3])-time.time()' in args[1]
    assert json.loads((tmp_path/'submit_intent.json').read_text())['compute_cap_usd']==5
    assert len([c for c in calls if c[0]=='POST'])==1
    with pytest.raises(ValueError,match='already attempted'):service.main()
