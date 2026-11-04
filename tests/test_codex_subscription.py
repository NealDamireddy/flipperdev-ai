import json
from pathlib import Path
from types import SimpleNamespace
from flipperdev.harness.codex_subscription import CodexSubscriptionAdapter
from flipperdev.harness.model_contract import ModelTurnRequest, TerminationReason


def test_subscription_auth_required(monkeypatch):
    monkeypatch.setattr('subprocess.run', lambda *a,**kw: SimpleNamespace(returncode=0,stdout='Logged in using an API key',stderr=''))
    result=CodexSubscriptionAdapter().generate_turn(ModelTurnRequest(messages=[]))
    assert result.termination_reason == TerminationReason.PROVIDER_ERROR
    assert 'ChatGPT login required' in result.error_detail


def test_subscription_command_and_usage(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','do-not-forward')
    monkeypatch.setattr('subprocess.run',lambda *a,**kw: SimpleNamespace(returncode=0,stdout='',stderr='Logged in using ChatGPT'))
    class Process:
        returncode=0
        def __init__(self,command,**kwargs):
            assert command[command.index('--model')+1]=='gpt-6-astra'
            assert command[command.index('--sandbox')+1]=='read-only'
            assert '--ignore-user-config' in command
            assert 'forced_login_method="chatgpt"' in command
            assert 'OPENAI_API_KEY' not in kwargs['env']
            Path(command[command.index('--output-last-message')+1]).write_text('Count bytes until null.')
            kwargs['stdout'].write(json.dumps({'type':'turn.completed','usage':{'input_tokens':120,'output_tokens':20}})+'\n')
        def communicate(self,*a,**kw): pass
    monkeypatch.setattr('subprocess.Popen',Process)
    result=CodexSubscriptionAdapter().generate_turn(ModelTurnRequest(messages=[]))
    assert result.termination_reason == TerminationReason.COMPLETE
    assert result.usage.total_tokens == 140
