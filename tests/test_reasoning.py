import json
import sys
import textwrap
import time

import pytest

from flipper_hardware.errors import HarnessError
from flipper_hardware.reasoning import CodexProvider, MAX_REQUEST_BYTES


PROPOSAL = {
    "rationale": "Check that the loader remains idle",
    "steps": [{"id": "extra_idle", "action": "command", "args": {"name": "loader_info"}}],
    "assertions": [{"step": "extra_idle", "check": "output_equals", "expected": "No application is running"}],
}
ANALYSIS = {
    "summary": "The original assertion failed",
    "findings": [{"observation": "The output differed", "evidence": ["assertion:1"]}],
    "next_action": "operator",
}


def fake_cli(tmp_path, body):
    py = tmp_path / "python"
    if not py.exists():
        py.symlink_to(sys.executable)
    path = tmp_path / "fake-codex"
    path.write_text(f"#!{py}\n" + textwrap.dedent('''\
        import json, os, pathlib, sys, time
        args = sys.argv[1:]
        def flag(name):
            return args[args.index(name) + 1]
        def emit(**event):
            print(json.dumps(event), flush=True)
        def start():
            emit(type='thread.started', thread_id='test-thread')
            emit(type='turn.started')
        def finish(raw, file_text=None):
            pathlib.Path(flag('--output-last-message')).write_text(raw if file_text is None else file_text)
            emit(type='item.completed', item={'type':'agent_message', 'text':raw})
            emit(type='turn.completed', usage={'input_tokens':72, 'cached_input_tokens':8, 'output_tokens':42})
        ''') + textwrap.dedent(body), encoding="utf-8")
    path.chmod(0o700)
    return path


def invoke(tmp_path, program, phase="proposal", timeout=4, context=None):
    backend = CodexProvider(fake_cli(tmp_path, program), model="gpt-6.1-sol")
    return backend.complete(phase, {} if context is None else context, tmp_path / "evidence", timeout)


def read(tmp_path, name):
    return json.loads((tmp_path / "evidence" / name).read_text())


def test_codex_uses_isolated_reasoning_invocation_and_preserves_usage(tmp_path, monkeypatch):
    for name in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_THREAD_ID", "PYTHONPATH", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(name, "synthetic-secret")
    context = {"objective": "Assess loader state", "baseline": {"name": "Counter"}}
    response = invoke(tmp_path, f'''
        assert args[0] == 'exec' and args[-1] == '-'
        assert {{'--ignore-user-config', '--ignore-rules', '--skip-git-repo-check', '--ephemeral',
                 '--json', '--strict-config'}}.issubset(args)
        assert flag('--sandbox') == 'read-only' and flag('--model') == 'gpt-6.1-sol'
        assert 'approval_policy="never"' in args and 'forced_login_method="chatgpt"' in args
        assert 'features.shell_tool=false' in args and 'features.apps=false' in args
        assert 'features.hooks=false' in args and 'features.multi_agent=false' in args
        assert 'web_search="disabled"' in args and 'mcp_servers={{}}' in args
        assert not list(pathlib.Path.cwd().iterdir())
        assert pathlib.Path.cwd().name == 'workspace'
        assert not any(k in os.environ for k in ('OPENAI_API_KEY','CODEX_API_KEY','CODEX_THREAD_ID',
                                                  'PYTHONPATH','AWS_SECRET_ACCESS_KEY'))
        schema = json.loads(pathlib.Path(flag('--output-schema')).read_text())
        assert schema['additionalProperties'] is False
        assert schema['required'] == ['rationale','steps','assertions']
        prompt = sys.stdin.read()
        assert 'Do not call any tools.' in prompt
        assert json.loads(prompt.split('CONTEXT JSON\\n')[1]) == {context!r}
        start()
        emit(type='item.completed', item={{'type':'reasoning','text':'transient reasoning'}})
        finish(json.dumps({PROPOSAL!r}))
    ''', context=context)
    assert response == PROPOSAL == read(tmp_path, "response.json")
    audit = read(tmp_path, "audit.json")
    assert audit["provider"] == "codex_cli"
    assert audit["status"] == "OK"
    assert audit["thread_id"] == "test-thread"
    assert "--strict-config" in audit["flags"]
    assert audit["usage"] == {"input_tokens": 72, "cached_input_tokens": 8, "output_tokens": 42}
    assert read(tmp_path, "request.json")["context"] == context
    events = (tmp_path / "evidence" / "events.jsonl").read_text()
    assert "transient reasoning" not in events
    assert {"type": "item.completed", "item_type": "reasoning"} in [json.loads(line) for line in events.splitlines()]


def test_analysis_schema_retains_citations(tmp_path):
    result = invoke(tmp_path, f"start()\nfinish(json.dumps({ANALYSIS!r}))", phase="analysis")
    assert result == ANALYSIS
    assert read(tmp_path, "schema.json")["required"] == ["summary", "findings", "next_action"]


def test_exact_requested_model_metadata_notice_is_audited(tmp_path):
    response = invoke(tmp_path, f'''
        emit(type='thread.started', thread_id='test-thread')
        emit(type='item.completed', item={{'type':'error','message':
             'Model metadata for `gpt-6.1-sol` not found. Defaulting to fallback metadata; '
             'this can degrade performance and cause issues.'}})
        emit(type='turn.started')
        finish(json.dumps({PROPOSAL!r}))
    ''')
    assert response == PROPOSAL
    assert read(tmp_path, "audit.json")["warnings"] == ["requested_model_metadata_fallback"]


@pytest.mark.parametrize("event_type", ["command_execution", "mcp_tool_call", "web_search", "file_change"])
def test_unexpected_tool_event_stops_before_accepting_response(tmp_path, event_type):
    began = time.monotonic()
    with pytest.raises(HarnessError) as error:
        invoke(tmp_path, f'''
            start()
            emit(type='item.started', item={{'type':{event_type!r}, 'command':'synthetic-untrusted-content'}})
            time.sleep(10)
        ''')
    assert error.value.code == "reasoning_tool_event"
    assert time.monotonic() - began < 3
    audit = read(tmp_path, "audit.json")
    assert audit["status"] == "ERROR" and audit["returncode"] == -9
    assert not (tmp_path / "evidence" / "response.json").exists()
    assert "synthetic-untrusted-content" not in (tmp_path / "evidence" / "events.jsonl").read_text()


@pytest.mark.parametrize(("body", "code"), [
    ("print('Unauthorized authentication token synthetic-secret', file=sys.stderr); sys.exit(1)", "reasoning_auth"),
    ("start(); emit(type='turn.failed',error={'message':'rate limit synthetic-secret'}); sys.exit(1)", "reasoning_quota"),
    ("start(); emit(type='item.completed',item={'type':'error','message':'model rerouted: a -> b'})",
     "reasoning_model_rerouted"),
    ("start(); emit(type='error',message='The model is not supported with this account')",
     "reasoning_model_unavailable"),
    ("print('bad CLI state synthetic-secret', file=sys.stderr); sys.exit(2)", "reasoning_provider"),
    ("print('plain non-json output')", "reasoning_protocol"),
    ("start()", "reasoning_protocol"),
    ("start(); finish('{\\\"rationale\\\":1,\\\"rationale\\\":2}')", "reasoning_response"),
    ("start(); finish('{}', file_text='[]')", "reasoning_response"),
    ("start(); finish('{\\\"status\\\":\\\"PASS\\\"}')", "reasoning_response"),
    ("start(); sys.stdout.write('x' * 600000)", "reasoning_output_limit"),
    ("start(); sys.stderr.write('x' * 100000)", "reasoning_output_limit"),
])
def test_failure_audit_excludes_raw_error_details(tmp_path, body, code):
    with pytest.raises(HarnessError) as error:
        invoke(tmp_path, body)
    assert error.value.code == code
    assert read(tmp_path, "audit.json")["error"]["code"] == code
    for artifact in (tmp_path / "evidence").iterdir():
        assert b"synthetic-secret" not in artifact.read_bytes()


def test_reasoning_timeout_reaps_worker(tmp_path):
    with pytest.raises(HarnessError) as error:
        invoke(tmp_path, "start(); time.sleep(20)", timeout=0.4)
    assert error.value.code == "reasoning_timeout"
    assert read(tmp_path, "audit.json")["returncode"] == -9


def test_oversized_input_never_starts_worker(tmp_path):
    marker = tmp_path / "launched"
    with pytest.raises(HarnessError) as error:
        invoke(tmp_path, f"pathlib.Path({str(marker)!r}).touch()", context={"source": "x" * MAX_REQUEST_BYTES})
    assert error.value.code == "reasoning_input_limit"
    assert not marker.exists()


def test_existing_evidence_refused(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "audit.json").write_text("existing")
    with pytest.raises(HarnessError) as error:
        invoke(tmp_path, "raise AssertionError('must not execute')")
    assert error.value.code == "reasoning_evidence_exists"
    assert (evidence / "audit.json").read_text() == "existing"
