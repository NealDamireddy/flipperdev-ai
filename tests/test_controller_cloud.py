"""Controller cloud readiness tests never allocate GPUs or invoke models."""
import importlib.util
import io
import json
from pathlib import Path
import time
import urllib.error
import pytest


def load_runner(monkeypatch):
    folder=Path(__file__).resolve().parents[1]/'tools/cloud_workflow'
    monkeypatch.syspath_prepend(str(folder))
    spec=importlib.util.spec_from_file_location('controller_cloud',folder/'run_controller.py')
    runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
    monkeypatch.setattr(runner,'CASES',[])
    monkeypatch.setattr(runner.time,'sleep',lambda _:None)
    return runner


def test_readiness_timeout_retries_without_allocating_or_starting_model(monkeypatch,tmp_path):
    runner=load_runner(monkeypatch);calls=[]
    (tmp_path/'submit_intent.json').write_text(json.dumps({'submitted_unix':time.time(),'max_running_seconds':5400}))
    def get(*args,**kwargs):
        calls.append(1)
        if len(calls)==1:raise TimeoutError('transient')
        return io.BytesIO(json.dumps({'state':'ready','expires_unix':time.time()+3000}).encode())
    monkeypatch.setattr(runner.urllib.request,'urlopen',get)
    runner.batch(tmp_path,tmp_path,'unused')
    assert len(calls)==2


def test_readiness_permission_error_does_not_loop(monkeypatch,tmp_path):
    runner=load_runner(monkeypatch)
    (tmp_path/'submit_intent.json').write_text(json.dumps({'submitted_unix':time.time(),'max_running_seconds':5400}))
    def forbidden(*args,**kwargs):raise urllib.error.HTTPError('https://example.invalid',403,'forbidden',{},None)
    monkeypatch.setattr(runner.urllib.request,'urlopen',forbidden)
    with pytest.raises(urllib.error.HTTPError):runner.batch(tmp_path,tmp_path,'unused')
