"""Explicit inference configuration and a bounded, read-only readiness check.

Environment configuration is captured with each run. Credentials stay in the
environment and are never written to the run configuration or readiness receipt.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from flipperdev.harness.chat_endpoint import open_endpoint


def configured_inference():
    return validate_inference({
        'base_url': os.environ.get('FLIPPER_INFERENCE_BASE_URL', 'http://127.0.0.1:8766/v1'),
        'model_id': os.environ.get('FLIPPER_INFERENCE_MODEL_ID', 'flipper-tuned'),
        'api_key_env': os.environ.get('FLIPPER_INFERENCE_API_KEY_ENV') or None,
        'qwen': os.environ.get('FLIPPER_INFERENCE_QWEN', 'true').lower() == 'true',
    })


def validate_inference(config):
    if not isinstance(config, dict) or set(config) != {'base_url', 'model_id', 'api_key_env', 'qwen'}:
        raise ValueError('Invalid inference configuration fields')
    if not isinstance(config['base_url'], str):
        raise ValueError('Inference base URL must be a string')
    base = config['base_url'].rstrip('/')
    parsed = urlsplit(base)
    try:
        parsed.port
    except ValueError:
        raise ValueError('Invalid inference endpoint port') from None
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or (parsed.scheme == 'http' and parsed.hostname not in ('localhost', '127.0.0.1', '::1'))):
        raise ValueError('Inference requires HTTPS or an HTTP loopback endpoint without embedded credentials')
    if not isinstance(config['model_id'], str) or not config['model_id'].strip():
        raise ValueError('Inference model ID is required')
    key_env = config['api_key_env']
    if key_env is not None and (not isinstance(key_env, str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', key_env)):
        raise ValueError('Invalid inference credential environment variable name')
    if not isinstance(config['qwen'], bool):
        raise ValueError('Inference qwen setting must be boolean')
    return {**config, 'base_url': base}


def api_key(config):
    name = config.get('api_key_env')
    if name and not os.environ.get(name):
        raise ValueError('Configured inference credential environment variable is unset')
    return os.environ.get(name) if name else None


def check_ready(config, timeout=3):
    """Verify that the exact configured model is advertised; make no inference call."""
    config = validate_inference(config)
    receipt = {'checked_at': time.time(), 'base_url': config['base_url'],
               'model_id': config['model_id'], 'ready': False,
               'scope': 'model_advertised; generation and tool calling remain untested'}
    try:
        key = api_key(config)
        headers = {'Authorization': 'Bearer ' + key} if key else {}
        try:
            request = urllib.request.Request(config['base_url'] + '/models', headers=headers)
            with open_endpoint(request, timeout=timeout) as response:
                data = json.loads(response.read(1024 * 1024))
            models = [row['id'] for row in data['data'] if isinstance(row, dict) and isinstance(row.get('id'), str)]
            receipt['protocol'] = 'models'
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            exc.close()
            # Existing cloud mailbox gateway exposes /health rather than /v1/models.
            parsed = urlsplit(config['base_url'])
            health_url = parsed.scheme + '://' + parsed.netloc + '/health'
            with open_endpoint(urllib.request.Request(health_url, headers=headers), timeout=timeout) as response:
                health = json.loads(response.read(1024 * 1024))
            command = health.get('command') or []
            model_index = command.index('--served-model-name') if '--served-model-name' in command else -1
            models = command[model_index + 1:model_index + 2] if model_index >= 0 else []
            if health.get('state') != 'ready':
                raise ValueError('Configured inference gateway is not ready')
            receipt['protocol'] = 'cloud_gateway_health'
            checkpoint = health.get('checkpoint_sha256')
            if isinstance(checkpoint, str) and re.fullmatch(r'[0-9a-f]{64}', checkpoint):
                receipt['checkpoint_sha256'] = checkpoint
        if config['model_id'] not in models:
            raise ValueError('Configured model is not advertised by inference endpoint')
        receipt['ready'] = True
    except urllib.error.HTTPError as exc:
        receipt['error'] = 'Inference readiness HTTP ' + str(exc.code)
        exc.close()
    except ValueError as exc:
        receipt['error'] = str(exc) if str(exc).startswith('Configured ') else 'Invalid inference readiness response'
    except Exception as exc:
        receipt['error'] = 'Inference readiness failed: ' + type(exc).__name__
    return receipt
