"""Adapter for explicitly configured hosted Chat Completions endpoints.

Qwen serving must normalize tool calls server-side. Raw XML fails closed.
No endpoint discovery, deployment, implicit credentials, or retries.
"""
import json
import time
import urllib.request
import urllib.error
from flipperdev.harness.model_contract import (
    AdapterCapabilities, ModelAdapter, ModelTurnResponse, NormalizedToolCall,
    Role, TerminationReason, TokenUsage,
)


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Inference requests can contain both credentials and private source.
        # Redirect targets have not been configured or authorized by the caller.
        return None


def open_endpoint(request, timeout):
    return urllib.request.build_opener(_RejectRedirects()).open(request, timeout=timeout)


class ChatEndpointAdapter(ModelAdapter):
    def __init__(self, base_url, model_id, api_key=None, qwen=False, timeout=120):
        if not base_url.startswith(('https://', 'http://localhost:', 'http://127.0.0.1:')):
            raise ValueError('Use HTTPS for remote inference endpoints')
        self.url = base_url.rstrip('/') + '/chat/completions'
        self._model_id = model_id
        self.api_key = api_key
        self.qwen = qwen
        self.timeout = timeout
        self.request_headers = {}

    @property
    def model_id(self):
        return self._model_id

    @property
    def capabilities(self):
        return AdapterCapabilities(provider_name='configured_chat_endpoint', protocol_family='chat_completions')

    def generate_turn(self, request):
        started = time.perf_counter()
        messages = []
        for message in request.messages:
            row = {'role': message.role.value, 'content': message.content}
            if message.tool_calls:
                row['tool_calls'] = [{'id': c.call_id, 'type': 'function', 'function': {'name': c.tool_name, 'arguments': json.dumps(c.arguments)}} for c in message.tool_calls]
            if message.role == Role.TOOL and message.tool_result:
                row.update(tool_call_id=message.tool_result.call_id, content=json.dumps(message.tool_result.model_dump(mode='json')))
            messages.append(row)
        body = dict(model=self.model_id, messages=messages, temperature=request.temperature, max_tokens=request.max_output_tokens)
        if request.tools:
            body['tools'] = [{'type': 'function', 'function': {'name': t.name, 'description': t.description, 'parameters': t.parameters_json_schema}} for t in request.tools]
            body['tool_choice'] = 'auto'
        if self.qwen:
            body['chat_template_kwargs'] = {'enable_thinking': False}
        headers = {'Content-Type': 'application/json', **self.request_headers}
        if self.api_key:
            headers['Authorization'] = 'Bearer ' + self.api_key
        try:
            req = urllib.request.Request(self.url, data=json.dumps(body).encode(), headers=headers)
            with open_endpoint(req, timeout=self.timeout) as stream:
                data = json.loads(stream.read(8 * 1024 * 1024))
            choice = data['choices'][0]
            msg = choice['message']
            calls = []
            for call in msg.get('tool_calls') or []:
                function = call['function']
                raw = function['arguments']
                try:
                    arguments = json.loads(raw)
                    if not isinstance(arguments, dict):
                        raise ValueError('Tool arguments must be an object')
                    error = None
                except (ValueError, TypeError):
                    arguments, error = {}, 'Invalid JSON tool arguments'
                calls.append(NormalizedToolCall(call_id=call['id'], tool_name=function['name'], arguments=arguments, raw_arguments_text=raw, parse_error=error))
            content = msg.get('content') or ''
            reason = TerminationReason.TOOL_CALL if calls else TerminationReason.COMPLETE
            if '<tool_call>' in content:
                reason = TerminationReason.INVALID_TOOL_CALL_FORMAT
                calls = []
            if choice.get('finish_reason') == 'length':
                reason = TerminationReason.MAX_TOKENS
                calls = []  # Never execute a truncated proposal.
            usage = data.get('usage') or {}
            return ModelTurnResponse(provider_name=self.capabilities.provider_name, model_id=self.model_id, assistant_text=content, tool_calls=calls, termination_reason=reason, usage=TokenUsage(prompt_tokens=usage.get('prompt_tokens', 0), completion_tokens=usage.get('completion_tokens', 0)), latency_ms=(time.perf_counter()-started)*1000)
        except urllib.error.HTTPError as exc:
            # Error bodies are untrusted and may echo the Authorization header.
            exc.close()
            return ModelTurnResponse(provider_name=self.capabilities.provider_name, model_id=self.model_id, termination_reason=TerminationReason.PROVIDER_ERROR, error_detail=f'HTTP {exc.code}')
        except Exception as exc:
            return ModelTurnResponse(provider_name=self.capabilities.provider_name, model_id=self.model_id, termination_reason=TerminationReason.PROVIDER_ERROR, error_detail=type(exc).__name__)
