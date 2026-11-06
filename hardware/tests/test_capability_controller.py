"""Offline controller boundaries: scripted reasoning, no device connection."""
import json
from pathlib import Path
import pytest
from flipper_hardware import controller
from flipper_hardware.cli import main
from test_verification import spec


def create(tmp_path, spec, *, missing=True):
    contract = json.loads((Path(__file__).parents[1] / 'contracts/counter.contract.json').read_text())
    contract['app'] = spec['app']
    if missing:
        contract['routes'][0]['actions'] = None
    path = tmp_path / 'contract.json'
    path.write_text(json.dumps(contract))
    objective = tmp_path / 'objective.json'
    objective.write_text(json.dumps({'version':2,'objective':'Check counter','contract':path.name}))
    directory = tmp_path / 'controller'
    controller.create_controller(objective, directory)
    return directory, path


class Provider:
    def __init__(self, response): self.response=response; self.calls=[]
    def complete(self, phase, context, evidence_dir, timeout):
        self.calls.append((phase, context))
        return self.response


def forbidden(**kwargs):
    raise AssertionError('hardware must never be accessed')


def test_ambiguity_stops_before_job_and_is_durable(tmp_path, spec):
    directory, _ = create(tmp_path, spec)
    provider = Provider({'rationale':'Need expected behavior', 'routes':[], 'ambiguities':[
        {'requirement_id':'interactive.transition','question':'Is OK the intended increment?', 'evidence':['source incomplete']}]})
    result=controller.run_controller(directory, provider=provider, device_factory=forbidden)
    assert result['controller_state']=='BLOCKED_EXPECTATION'
    assert result['test_verdict']=='NOT_RUN' and result['ambiguities']
    assert not (directory/'job').exists()
    assert provider.calls[0][0]=='navigation'
    assert controller.resume_controller(directory,provider=provider,device_factory=forbidden)==result
    assert len(provider.calls)==1


def test_agent_cannot_override_oracle(tmp_path, spec):
    directory,_=create(tmp_path,spec)
    provider=Provider({'rationale':'cheat','routes':[], 'ambiguities':[], 'states':{}})
    result=controller.run_controller(directory,provider=provider,device_factory=forbidden)
    assert result['controller_state']=='MODEL_ERROR'
    assert not (directory/'job').exists()


def test_frozen_contract_tamper_rejected(tmp_path,spec):
    directory,_=create(tmp_path,spec)
    path=directory/'contract.json'; path.chmod(0o600); path.write_text('{}')
    provider=Provider({})
    result=controller.run_controller(directory,provider=provider,device_factory=forbidden)
    assert result['error']['code']=='controller_input_changed'
    assert not provider.calls


def test_offline_compile_cli_and_no_overwrite(tmp_path,spec,capsys):
    _,path=create(tmp_path,spec,missing=False)
    output=tmp_path/'compiled.json'
    assert main(['contract-compile',str(path),'--output',str(output)])==0
    parsed=json.loads(output.read_text())
    assert len(parsed['capabilities']['checks'])==4
    assert main(['validate',str(output)])==0
    assert main(['contract-compile',str(path),'--output',str(output)])==2


def test_compile_output_parent_symlink(tmp_path,spec):
    _,path=create(tmp_path,spec,missing=False)
    actual=tmp_path/'actual'; actual.mkdir()
    alias=tmp_path/'alias'; alias.symlink_to(actual, target_is_directory=True)
    output=alias/'compiled.json'
    assert main(['contract-compile',str(path),'--output',str(output)])==0
    assert main(['validate',str(output)])==0


@pytest.mark.parametrize("returncode", [0, None])
def test_provider_cleanup_permission_race_requires_exited_child(monkeypatch,returncode):
    from flipper_hardware import reasoning
    from types import SimpleNamespace
    waited=[]
    process=SimpleNamespace(pid=123, poll=lambda:returncode, wait=lambda:waited.append(True))
    def denied(*args): raise PermissionError('group already exiting')
    monkeypatch.setattr(reasoning.os,'killpg',denied)
    if returncode is None:
        with pytest.raises(PermissionError): reasoning._kill(process)
        assert not waited
    else:
        reasoning._kill(process)
        assert waited==[True]
