"""Tuned endpoint reasoning stays bounded and never invokes a coding CLI."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

import pytest

from test_policy_independent import acceptance_spec
from flipper_hardware.errors import HarnessError
from flipper_hardware.reasoning import ChatEndpointProvider, MAX_RESPONSE_BYTES

ANSWER = {'summary': 'Recorded observations require operator review.',
          'findings': [{'observation': 'Reported failure.', 'evidence': ['report-summary']}],
          'next_action': 'operator'}


def envelope(answer=ANSWER):
    return {'model': 'flipper-tuned', 'choices': [{'finish_reason': 'stop', 'message': {
        'role': 'assistant', 'content': json.dumps(answer)}}], 'usage': {'prompt_tokens': 3}}


@contextmanager
def endpoint(payload, status=200):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(payload if isinstance(payload, bytes) else json.dumps(payload).encode())

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/v1', requests
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_tuned_provider_uses_json_schema_without_tools_or_codex(tmp_path, monkeypatch):
    monkeypatch.setattr('subprocess.Popen', lambda *a, **k: pytest.fail('No CLI is allowed'))
    with endpoint(envelope()) as (url, requests):
        provider = ChatEndpointProvider(url, api_key='test-private-key')
        assert provider.complete('analysis', {'report': 'data'}, tmp_path / 'evidence', 2) == ANSWER
    path, headers, body = requests[0]
    assert path == '/v1/chat/completions'
    assert headers['Authorization'] == 'Bearer test-private-key'
    assert headers['X-Request-Id'] == json.loads((tmp_path / 'evidence/audit.json').read_text())['request_id']
    assert 'tools' not in body and 'tool_choice' not in body
    assert body['response_format']['json_schema']['strict'] is True
    assert body['chat_template_kwargs'] == {'enable_thinking': False}
    assert json.loads((tmp_path / 'evidence/audit.json').read_text())['status'] == 'OK'
    assert all('test-private-key' not in p.read_text() for p in (tmp_path / 'evidence').iterdir())


@pytest.mark.parametrize('mutation', ['wrong_model', 'length', 'tools', 'multiple', 'schema', 'duplicate', 'nan', 'raw_xml'])
def test_malformed_endpoint_response_fails_closed(tmp_path, mutation):
    data = envelope()
    if mutation == 'wrong_model': data['model'] = 'other'
    if mutation == 'length': data['choices'][0]['finish_reason'] = 'length'
    if mutation == 'tools': data['choices'][0]['message']['tool_calls'] = [{'id': 'unsafe'}]
    if mutation == 'multiple': data['choices'] *= 2
    if mutation == 'schema': data['choices'][0]['message']['content'] = '{"summary": "missing fields"}'
    if mutation == 'duplicate': data['choices'][0]['message']['content'] = '{"summary":"a","summary":"b"}'
    if mutation == 'nan': data['choices'][0]['message']['content'] = '{"summary":NaN}'
    if mutation == 'raw_xml': data['choices'][0]['message']['content'] = '<tool_call>unsafe</tool_call>'
    with endpoint(data) as (url, requests):
        with pytest.raises(HarnessError) as error:
            ChatEndpointProvider(url).complete('analysis', {}, tmp_path / 'evidence', 2)
    assert error.value.code == 'reasoning_response'
    assert len(requests) == 1
    assert json.loads((tmp_path / 'evidence/audit.json').read_text())['status'] == 'ERROR'
    assert not (tmp_path / 'evidence/response.json').exists()


@pytest.mark.parametrize('status', [401, 429, 500])
def test_endpoint_failure_is_recorded_without_diagnostics_or_retry(tmp_path, status):
    with endpoint(b'private-secret-diagnostic', status=status) as (url, requests):
        with pytest.raises(HarnessError, match=f'HTTP {status}'):
            ChatEndpointProvider(url).complete('analysis', {}, tmp_path / 'evidence', 2)
    assert len(requests) == 1
    assert 'private-secret' not in (tmp_path / 'evidence/audit.json').read_text()


def test_oversized_endpoint_response_is_rejected(tmp_path):
    with endpoint(b'x' * (MAX_RESPONSE_BYTES * 2 + 1)) as (url, _):
        with pytest.raises(HarnessError) as error:
            ChatEndpointProvider(url).complete('analysis', {}, tmp_path / 'evidence', 2)
    assert error.value.code == 'reasoning_output_limit'


@pytest.mark.parametrize('url', ['http://remote.example/v1', 'https://user:secret@host/v1', 'https://host/v1?key=secret'])
def test_endpoint_url_rejects_remote_plaintext_and_embedded_credentials(url):
    with pytest.raises(ValueError):
        ChatEndpointProvider(url)


def test_cli_provider_selection_keeps_legacy_explicit_and_tuned_independent():
    from flipper_hardware.cli import _parser, _reasoning_provider
    from flipper_hardware.reasoning import CodexProvider, DEFAULT_MODEL
    args = _parser().parse_args(['supervisor-run', 'run', '--provider', 'chat-endpoint'])
    provider = _reasoning_provider(args)
    assert isinstance(provider, ChatEndpointProvider) and provider.model == 'flipper-tuned'
    legacy = _reasoning_provider(_parser().parse_args(['supervisor-run', 'run']))
    assert isinstance(legacy, CodexProvider) and legacy.model == DEFAULT_MODEL


def test_endpoint_failure_prevents_supervisor_from_claiming_device(tmp_path, acceptance_spec):
    from test_supervisor import create, no_device
    from flipper_hardware.supervisor import run_supervisor
    directory, _ = create(tmp_path, acceptance_spec)
    with endpoint(b'not authorized', status=401) as (url, requests):
        result = run_supervisor(directory, provider=ChatEndpointProvider(url), device_factory=no_device)
    assert result['supervisor_state'] == 'MODEL_ERROR'
    assert result['test_verdict'] == result['acceptance_verdict'] == 'NOT_RUN'
    assert result['error']['code'] == 'reasoning_http'
    assert len(requests) == 1
    assert not (directory / 'job').exists()
