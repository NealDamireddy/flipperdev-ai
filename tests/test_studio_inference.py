import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from flipperdev.studio import inference, server
from flipperdev.studio.state import read
from flipperdev.harness.controller import ControllerWorkflowExecutor
from flipperdev.harness.model_contract import DeterministicReplayAdapter
from flipperdev.harness.model_contract import ModelTurnRequest, TerminationReason
from flipperdev.studio.worker import JournalAdapter


@pytest.fixture
def endpoint():
    class Handler(BaseHTTPRequestHandler):
        gateway = False
        model = 'my-tuned-model'
        def do_GET(self):
            if self.path == '/v1/models' and not self.gateway:
                body = {'data': [{'id': self.model}]}
            elif self.path == '/health' and self.gateway:
                body = {'state': 'ready', 'command': ['vllm', '--served-model-name', self.model], 'checkpoint_sha256': 'a' * 64}
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200); self.end_headers(); self.wfile.write(json.dumps(body).encode())
        def log_message(self, *args): pass
    running = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=running.serve_forever, daemon=True); thread.start()
    config = {'base_url': f'http://127.0.0.1:{running.server_port}/v1', 'model_id': Handler.model, 'api_key_env': None, 'qwen': True}
    yield config, Handler
    running.shutdown(); running.server_close()


def test_explicit_endpoint_readiness_and_gateway(endpoint):
    config, handler = endpoint
    receipt = inference.check_ready(config)
    assert receipt['ready'] and receipt['protocol'] == 'models'
    handler.gateway = True
    receipt = inference.check_ready(config)
    assert receipt['ready'] and receipt['checkpoint_sha256'] == 'a' * 64
    assert receipt['protocol'] == 'cloud_gateway_health'
    handler.model = 'different-model'
    assert not inference.check_ready(config)['ready']


def test_credentials_and_endpoint_validation(monkeypatch):
    for base in ('http://remote.example/v1', 'https://user:secret@example.com/v1', 'https://example.com/v1?secret=x'):
        with pytest.raises(ValueError):
            inference.validate_inference({'base_url': base, 'model_id': 'tuned', 'api_key_env': None, 'qwen': True})
    monkeypatch.setenv('FLIPPER_INFERENCE_API_KEY_ENV', 'MISSING_TEST_INFERENCE_KEY')
    monkeypatch.delenv('MISSING_TEST_INFERENCE_KEY', raising=False)
    receipt = inference.check_ready(inference.configured_inference())
    assert not receipt['ready'] and 'unset' in receipt['error']


@pytest.mark.parametrize('config', [None, [], {'base_url': 123, 'model_id': 'tuned', 'api_key_env': None, 'qwen': True},
    {'base_url': 'http://127.0.0.1:invalid/v1', 'model_id': 'tuned', 'api_key_env': None, 'qwen': True}])
def test_malformed_inference_configuration_is_rejected(config):
    with pytest.raises(ValueError):
        inference.validate_inference(config)


def test_worker_honors_queued_cancellation_before_inference(tmp_path, monkeypatch):
    from flipperdev.studio import worker
    (tmp_path / 'cancel').touch()
    monkeypatch.setattr(worker, 'check_ready', lambda config: pytest.fail('Canceled run checked inference'))
    monkeypatch.setattr(worker.JournalAdapter, 'generate_turn', lambda *args: pytest.fail('Canceled run sent inference'))
    worker.run(tmp_path)
    assert read(tmp_path / 'status.json')['state'] == 'stopped'


def test_worker_records_corrupt_configuration_failure(tmp_path):
    from flipperdev.studio import worker
    (tmp_path / 'config.json').write_text('{broken')
    worker.run(tmp_path)
    status = read(tmp_path / 'status.json')
    assert status['state'] == 'error'
    assert not status.get('verified_success', False)


@pytest.mark.parametrize('reason', [TerminationReason.TIMEOUT, TerminationReason.INVALID_TOOL_CALL_FORMAT,
    TerminationReason.MAX_TOKENS, TerminationReason.TOOL_CALL])
def test_worker_rejects_failed_planning_before_coding(tmp_path, monkeypatch, reason):
    from flipperdev.studio import worker
    from flipperdev.studio.state import save
    from flipperdev.harness.model_contract import ModelTurnResponse
    config = {'id': 'a' * 32, 'title': 'Test', 'prompt': 'Build a counter', 'profile': 'custom',
        'inference': {'base_url': 'http://127.0.0.1:9999/v1', 'model_id': 'frozen-model', 'api_key_env': None, 'qwen': True},
        'build_target': {'build_profile': 'test', 'sdk_state_dir': str(tmp_path), 'api_version': '88.2'}}
    save(tmp_path / 'config.json', config)
    class Probe:
        def __init__(self, *args, **kwargs): pass
        def sdk_identity(self): return {'test': True}
        def close(self): pass
    monkeypatch.setattr(worker, 'configured_target', lambda *args: config['build_target'])
    monkeypatch.setattr(worker, 'ProgressExecutor', Probe)
    monkeypatch.setattr(worker, 'configured_inference', lambda: pytest.fail('Frozen config was replaced'))
    monkeypatch.setattr(worker, 'check_ready', lambda selected: {'ready': selected == config['inference']})
    monkeypatch.setattr(worker.JournalAdapter, 'generate_turn', lambda *args: ModelTurnResponse(
        provider_name='test', model_id='frozen-model', termination_reason=reason, assistant_text='partial plan'))
    monkeypatch.setattr(worker, 'FlipperCodingAgent', lambda *args, **kwargs: pytest.fail('Invalid plan started coding'))
    worker.run(tmp_path)
    status = read(tmp_path / 'status.json')
    assert status['state'] == 'error'
    assert reason.value in status['error']


def test_studio_run_without_cloud_captures_config_and_disables_codex(tmp_path, monkeypatch, endpoint):
    config, handler = endpoint
    monkeypatch.setenv('FLIPPER_INFERENCE_BASE_URL', config['base_url'])
    monkeypatch.setenv('FLIPPER_INFERENCE_MODEL_ID', config['model_id'])
    monkeypatch.delenv('FLIPPER_INFERENCE_API_KEY_ENV', raising=False)
    monkeypatch.setattr(server, 'configured_target', lambda *args: {'build_profile': 'momentum'})
    launches = []
    monkeypatch.setattr(server, 'launch', lambda module, directory: launches.append((module, directory)))
    running = ThreadingHTTPServer(('127.0.0.1', 0), server.make_handler(tmp_path, 'test-token'))
    thread = threading.Thread(target=running.serve_forever, daemon=True); thread.start()
    def start(payload=None):
        request = urllib.request.Request(f'http://127.0.0.1:{running.server_port}/api/run/start', data=json.dumps(payload or {'prompt':'A simple app'}).encode(), headers={'X-Studio-Token':'test-token'})
        return urllib.request.urlopen(request)
    try:
        handler.model = 'wrong-model'
        with pytest.raises(urllib.error.HTTPError): start()
        assert not launches
        assert not list((tmp_path / 'runs').glob('*'))
        handler.model = config['model_id']
        with pytest.raises(urllib.error.HTTPError): start({'prompt':'A simple app', 'parent':'a' * 32})
        with pytest.raises(urllib.error.HTTPError): start({'prompt':'A simple app', 'frontier':'false'})
        assert not list((tmp_path / 'runs').glob('*'))
        with start() as response: assert response.status == 200
        assert len(launches) == 1
        directory = launches[0][1]
        saved = read(directory / 'config.json')
        assert saved['inference'] == config
        assert saved['frontier'] is False and saved['cloud_session_id'] is None
        assert read(directory / 'inference_readiness.json')['ready'] is True
        monkeypatch.setenv('FLIPPER_INFERENCE_MODEL_ID', 'new-model')
        assert read(directory / 'config.json')['inference']['model_id'] == config['model_id']
    finally:
        running.shutdown(); running.server_close()


def test_model_only_controller_has_no_frontier_tool_or_instructions(tmp_path):
    executor = ControllerWorkflowExecutor(tmp_path/'workspace', behavior_suite=None, evidence_dir=tmp_path/'evidence', enable_rag=False)
    try:
        assert 'ask_frontier' not in {tool.name for tool in executor.get_tool_specs()}
        assert 'frontier specialist' not in executor.system_prompt()
        executor.frontier = DeterministicReplayAdapter([])
        assert 'ask_frontier' in {tool.name for tool in executor.get_tool_specs()}
        assert 'frontier specialist' in executor.system_prompt()
    finally:
        executor.close()


@pytest.mark.parametrize('mode', ['redirect_models', 'redirect_health', 'echo_error'])
def test_credential_requests_reject_redirects_and_never_record_error_bodies(tmp_path, monkeypatch, mode):
    secret = 'synthetic-inference-secret-do-not-record'
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self): self.reply()
        def do_POST(self): self.reply()
        def reply(self):
            requests.append((self.path, self.headers.get('Authorization')))
            if self.path == '/v1/models' and mode == 'redirect_health':
                self.send_response(404); self.end_headers(); return
            if mode == 'echo_error':
                self.send_response(503); self.end_headers()
                self.wfile.write(json.dumps({'error': self.headers.get('Authorization')}).encode())
                return
            self.send_response(302)
            self.send_header('Location', '/stolen')
            self.end_headers()
            self.wfile.write(secret.encode())
        def log_message(self, *args): pass
    running = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=running.serve_forever, daemon=True); thread.start()
    monkeypatch.setenv('TEST_INFERENCE_SECRET', secret)
    config = {'base_url': f'http://127.0.0.1:{running.server_port}/v1', 'model_id': 'tuned', 'api_key_env': 'TEST_INFERENCE_SECRET', 'qwen': False}
    try:
        receipt = inference.check_ready(config)
        assert not receipt['ready']
        assert secret not in json.dumps(receipt)
        adapter = JournalAdapter(config['base_url'], config['model_id'], api_key=secret)
        adapter.directory = tmp_path
        result = adapter.generate_turn(ModelTurnRequest(messages=[]))
        assert result.termination_reason == TerminationReason.PROVIDER_ERROR
        assert result.error_detail == ('HTTP 503' if mode == 'echo_error' else 'HTTP 302')
        assert not any(path == '/stolen' for path, _ in requests)
        assert all(auth == 'Bearer ' + secret for _, auth in requests)
        assert all(secret not in path.read_text() for path in tmp_path.glob('*.json'))
    finally:
        running.shutdown(); running.server_close()
