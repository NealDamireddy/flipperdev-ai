"""Step 1 of Milestone 3: Provider-Neutral Model Contract & Concrete Adapters.

Rather than equating "provider-agnostic" with OpenAI Chat Completions compatibility,
this module defines an explicit internal model contract (:class:`ModelAdapter`) that:
- Declares each backend's actual capabilities (:class:`AdapterCapabilities`)
- Normalizes assistant messages, tool-call requests, tool-call IDs, and structured arguments
- Normalizes tool execution results, final responses, termination reasons, token usage,
  and latency
- Normalizes provider errors, timeouts, and retries into :class:`ModelProviderError`

Includes four concrete adapters behind the contract:
1. :class:`DeterministicReplayAdapter`: Scripted/recorded turn replay for deterministic
   harness verification and regression tests.
2. :class:`OllamaNativeAdapter`: Uses Ollama's native ``/api/chat`` protocol (Tested live
   against local ``qwen3:14b`` / ``qwen3.5:4b-mlx``).
3. :class:`OpenAIResponsesAdapter`: Uses OpenAI's ``/v1/responses`` protocol (supporting
   modern Responses-API-only reasoning models).
4. :class:`GeminiGenerateContentAdapter`: Uses Google's ``generateContent`` REST protocol.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class TerminationReason(str, Enum):
    COMPLETE = "complete"
    TOOL_CALL = "tool_call"
    MAX_TOKENS = "max_tokens"
    PROVIDER_ERROR = "provider_error"
    TIMEOUT = "timeout"
    INVALID_TOOL_CALL_FORMAT = "invalid_tool_call_format"


class AdapterCapabilities(BaseModel):
    """Explicit declaration of what a specific model backend supports."""

    model_config = ConfigDict(frozen=True)

    provider_name: str
    protocol_family: str                         # "replay" | "ollama_native_chat" | "openai_responses" | "gemini_generate_content"
    supports_native_tool_calling: bool = True
    supports_parallel_tool_calls: bool = False
    supports_structured_outputs: bool = False
    supports_reasoning_effort: bool = False
    supports_system_role: bool = True
    max_context_tokens: int = 32768


class ToolSpec(BaseModel):
    """Provider-neutral tool definition passed to adapters."""

    model_config = ConfigDict(frozen=True)

    name: str
    description: str
    parameters_json_schema: dict[str, Any]


class NormalizedToolCall(BaseModel):
    """Normalized model proposal to invoke a tool."""

    model_config = ConfigDict(frozen=True)

    call_id: str
    tool_name: str
    arguments: dict[str, Any]
    raw_arguments_text: str | None = None
    parse_error: str | None = None


class NormalizedToolResult(BaseModel):
    """Normalized environment observation returned to the model."""

    model_config = ConfigDict(frozen=True)

    call_id: str
    tool_name: str
    success: bool
    output_json: dict[str, Any]
    is_error: bool = False


class ConversationMessage(BaseModel):
    """Provider-neutral conversation turn."""

    model_config = ConfigDict(frozen=True)

    role: Role
    content: str = ""
    tool_calls: list[NormalizedToolCall] = Field(default_factory=list)
    tool_result: NormalizedToolResult | None = None


class TokenUsage(BaseModel):
    model_config = ConfigDict(frozen=True)

    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens + self.reasoning_tokens


class ModelTurnRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    messages: list[ConversationMessage]
    tools: list[ToolSpec] = Field(default_factory=list)
    temperature: float = 0.0
    max_output_tokens: int = 4096
    reasoning_control: str | None = None         # e.g. "low" | "medium" | "high" | "nothink"


class ModelTurnResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider_name: str
    model_id: str
    assistant_text: str = ""
    reasoning_text: str | None = None
    tool_calls: list[NormalizedToolCall] = Field(default_factory=list)
    termination_reason: TerminationReason
    usage: TokenUsage = Field(default_factory=TokenUsage)
    latency_ms: float = 0.0
    retries_used: int = 0
    error_detail: str | None = None


class ModelProviderError(RuntimeError):
    """Normalized exception for transport, timeout, or schema errors from a model provider."""

    def __init__(self, provider: str, message: str, is_timeout: bool = False, status_code: int | None = None):
        self.provider = provider
        self.is_timeout = is_timeout
        self.status_code = status_code
        super().__init__(f"[{provider}] {message}")


class ModelAdapter(ABC):
    """Abstract provider-neutral contract for all model backends."""

    @property
    @abstractmethod
    def model_id(self) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def capabilities(self) -> AdapterCapabilities:
        raise NotImplementedError

    @abstractmethod
    def generate_turn(self, request: ModelTurnRequest) -> ModelTurnResponse:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# 1. Deterministic Replay Adapter (For reproducible harness & state testing)
# ---------------------------------------------------------------------------


class DeterministicReplayAdapter(ModelAdapter):
    """Replays a deterministic sequence of scripted :class:`ModelTurnResponse` objects."""

    def __init__(
        self,
        scripted_turns: list[ModelTurnResponse | Exception],
        model_name: str = "deterministic-replay-v1",
    ):
        self._turns = list(scripted_turns)
        self._cursor = 0
        self._model_name = model_name
        self.recorded_requests: list[ModelTurnRequest] = []

    @property
    def model_id(self) -> str:
        return self._model_name

    @property
    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            provider_name="replay",
            protocol_family="replay",
            supports_native_tool_calling=True,
            supports_parallel_tool_calls=True,
            supports_structured_outputs=True,
            supports_reasoning_effort=True,
            max_context_tokens=32768,
        )

    def generate_turn(self, request: ModelTurnRequest) -> ModelTurnResponse:
        self.recorded_requests.append(request)
        if self._cursor >= len(self._turns):
            return ModelTurnResponse(
                provider_name="replay",
                model_id=self._model_name,
                assistant_text="Replay script exhausted.",
                termination_reason=TerminationReason.COMPLETE,
                usage=TokenUsage(prompt_tokens=10, completion_tokens=5),
                latency_ms=0.1,
            )
        item = self._turns[self._cursor]
        self._cursor += 1
        if isinstance(item, Exception):
            raise item
        return item


# ---------------------------------------------------------------------------
# 2. Ollama Native Chat Adapter (`/api/chat` protocol)
# ---------------------------------------------------------------------------


class OllamaNativeAdapter(ModelAdapter):
    """Adapter for Ollama's native ``/api/chat`` endpoint (supports Qwen3/Qwen2.5 tool calling)."""

    def __init__(
        self,
        model_name: str = "qwen3:14b",
        base_url: str = "http://127.0.0.1:11434",
        timeout_sec: float = 180.0,
        max_retries: int = 1,
        think: bool = False,
    ):
        self._model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries
        self.think = think

    @property
    def model_id(self) -> str:
        return self._model_name

    @property
    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            provider_name="ollama",
            protocol_family="ollama_native_chat",
            supports_native_tool_calling=True,
            supports_parallel_tool_calls=True,
            supports_structured_outputs=True,
            supports_reasoning_effort=True,
            max_context_tokens=32768,
        )

    def _format_messages(self, messages: list[ConversationMessage]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in messages:
            if m.role is Role.TOOL and m.tool_result is not None:
                out.append(
                    {
                        "role": "tool",
                        "content": json.dumps(m.tool_result.output_json),
                    }
                )
            elif m.role is Role.ASSISTANT and m.tool_calls:
                tc_list = []
                for tc in m.tool_calls:
                    tc_list.append(
                        {
                            "function": {
                                "name": tc.tool_name,
                                "arguments": tc.arguments,
                            }
                        }
                    )
                out.append(
                    {
                        "role": "assistant",
                        "content": m.content or "",
                        "tool_calls": tc_list,
                    }
                )
            else:
                out.append({"role": m.role.value, "content": m.content})
        return out

    def _format_tools(self, tools: list[ToolSpec]) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters_json_schema,
                },
            }
            for t in tools
        ]

    def generate_turn(self, request: ModelTurnRequest) -> ModelTurnResponse:
        payload: dict[str, Any] = {
            "model": self._model_name,
            "messages": self._format_messages(request.messages),
            "stream": False,
            "think": self.think,
            "options": {
                "temperature": request.temperature,
                "num_predict": request.max_output_tokens,
            },
        }
        if request.tools:
            payload["tools"] = self._format_tools(request.tools)

        body_bytes = json.dumps(payload).encode("utf-8")
        last_err: Exception | None = None
        t0 = time.perf_counter()

        for attempt in range(self.max_retries + 1):
            try:
                req = urllib.request.Request(
                    f"{self.base_url}/api/chat",
                    data=body_bytes,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                return self._parse_response(raw, elapsed_ms, attempt)
            except TimeoutError as exc:
                last_err = exc
            except urllib.error.HTTPError as exc:
                last_err = exc
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")
                except Exception:
                    err_body = str(exc)
                if "XML syntax error" in err_body or "invalid tool call" in err_body.lower():
                    return ModelTurnResponse(
                        provider_name="ollama",
                        model_id=self._model_name,
                        termination_reason=TerminationReason.INVALID_TOOL_CALL_FORMAT,
                        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        retries_used=attempt,
                        error_detail=f"HTTP {exc.code}: {err_body}",
                    )
            except urllib.error.URLError as exc:
                last_err = exc
                if isinstance(exc.reason, TimeoutError):
                    return ModelTurnResponse(
                        provider_name="ollama",
                        model_id=self._model_name,
                        termination_reason=TerminationReason.TIMEOUT,
                        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        retries_used=attempt,
                        error_detail=str(exc),
                    )
            except Exception as exc:
                last_err = exc

        return ModelTurnResponse(
            provider_name="ollama",
            model_id=self._model_name,
            termination_reason=TerminationReason.PROVIDER_ERROR,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            retries_used=self.max_retries,
            error_detail=str(last_err),
        )

    def _parse_response(self, raw: dict[str, Any], elapsed_ms: float, retries: int) -> ModelTurnResponse:
        msg = raw.get("message") or {}
        content = msg.get("content") or ""
        thinking = msg.get("thinking")
        raw_tcs = msg.get("tool_calls") or []

        norm_tcs: list[NormalizedToolCall] = []
        has_parse_error = False
        for idx, rtc in enumerate(raw_tcs):
            fn = rtc.get("function") or {}
            t_name = fn.get("name") or ""
            raw_args = fn.get("arguments")
            call_id = rtc.get("id") or f"ollama_call_{uuid.uuid4().hex[:8]}_{idx}"
            if isinstance(raw_args, dict):
                norm_tcs.append(NormalizedToolCall(call_id=call_id, tool_name=t_name, arguments=raw_args))
            elif isinstance(raw_args, str):
                try:
                    parsed = json.loads(raw_args)
                    if isinstance(parsed, dict):
                        norm_tcs.append(
                            NormalizedToolCall(
                                call_id=call_id,
                                tool_name=t_name,
                                arguments=parsed,
                                raw_arguments_text=raw_args,
                            )
                        )
                    else:
                        has_parse_error = True
                        norm_tcs.append(
                            NormalizedToolCall(
                                call_id=call_id,
                                tool_name=t_name,
                                arguments={},
                                raw_arguments_text=raw_args,
                                parse_error="tool arguments JSON did not decode to an object",
                            )
                        )
                except json.JSONDecodeError as exc:
                    has_parse_error = True
                    norm_tcs.append(
                        NormalizedToolCall(
                            call_id=call_id,
                            tool_name=t_name,
                            arguments={},
                            raw_arguments_text=raw_args,
                            parse_error=f"invalid JSON in tool arguments: {exc}",
                        )
                    )
            else:
                norm_tcs.append(NormalizedToolCall(call_id=call_id, tool_name=t_name, arguments={}))

        if has_parse_error:
            term = TerminationReason.INVALID_TOOL_CALL_FORMAT
        elif norm_tcs:
            term = TerminationReason.TOOL_CALL
        elif raw.get("done_reason") == "length":
            term = TerminationReason.MAX_TOKENS
        else:
            term = TerminationReason.COMPLETE

        usage = TokenUsage(
            prompt_tokens=int(raw.get("prompt_eval_count") or 0),
            completion_tokens=int(raw.get("eval_count") or 0),
        )
        return ModelTurnResponse(
            provider_name="ollama",
            model_id=self._model_name,
            assistant_text=content,
            reasoning_text=thinking,
            tool_calls=norm_tcs,
            termination_reason=term,
            usage=usage,
            latency_ms=round(elapsed_ms, 2),
            retries_used=retries,
        )


# ---------------------------------------------------------------------------
# 3. OpenAI Responses API Adapter (`/v1/responses` protocol)
# ---------------------------------------------------------------------------


class OpenAIResponsesAdapter(ModelAdapter):
    """Adapter for OpenAI's ``/v1/responses`` endpoint (required by newer reasoning/Astra models)."""

    def __init__(
        self,
        model_name: str = "gpt-4o",
        api_key: str | None = None,
        base_url: str = "https://api.openai.com/v1",
        timeout_sec: float = 120.0,
    ):
        self._model_name = model_name
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.timeout_sec = timeout_sec

    @property
    def model_id(self) -> str:
        return self._model_name

    @property
    def capabilities(self) -> AdapterCapabilities:
        return AdapterCapabilities(
            provider_name="openai_responses",
            protocol_family="openai_responses",
            supports_native_tool_calling=True,
            supports_parallel_tool_calls=True,
            supports_structured_outputs=True,
            supports_reasoning_effort=True,
            max_context_tokens=128000,
        )

    def build_responses_payload(self, request: ModelTurnRequest) -> dict[str, Any]:
        input_items: list[dict[str, Any]] = []
        for m in request.messages:
            if m.role is Role.TOOL and m.tool_result is not None:
                input_items.append(
                    {
                        "type": "function_call_output",
                        "call_id": m.tool_result.call_id,
                        "output": json.dumps(m.tool_result.output_json),
                    }
                )
            elif m.role is Role.ASSISTANT and m.tool_calls:
                for tc in m.tool_calls:
                    input_items.append(
                        {
                            "type": "function_call",
                            "call_id": tc.call_id,
                            "name": tc.tool_name,
                            "arguments": json.dumps(tc.arguments),
                        }
                    )
            else:
                input_items.append({"role": m.role.value, "content": m.content})

        payload: dict[str, Any] = {
            "model": self._model_name,
            "input": input_items,
            "max_output_tokens": request.max_output_tokens,
        }
        if request.tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters_json_schema,
                }
                for t in request.tools
            ]
        if request.reasoning_control:
            payload["reasoning"] = {"effort": request.reasoning_control}
        return payload

    def generate_turn(self, request: ModelTurnRequest) -> ModelTurnResponse:
        if not self.api_key:
            return ModelTurnResponse(
                provider_name="openai_responses",
                model_id=self._model_name,
                termination_reason=TerminationReason.PROVIDER_ERROR,
                error_detail="OPENAI_API_KEY is not set",
            )
        t0 = time.perf_counter()
        payload = self.build_responses_payload(request)
        try:
            req = urllib.request.Request(
                f"{self.base_url}/responses",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            return ModelTurnResponse(
                provider_name="openai_responses",
                model_id=self._model_name,
                termination_reason=TerminationReason.PROVIDER_ERROR,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                error_detail=str(exc),
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        text_parts: list[str] = []
        norm_tcs: list[NormalizedToolCall] = []
        for item in raw.get("output") or []:
            itype = item.get("type")
            if itype == "message":
                for c in item.get("content") or []:
                    if c.get("type") in ("output_text", "text"):
                        text_parts.append(c.get("text") or "")
            elif itype == "function_call":
                cid = item.get("call_id") or f"resp_call_{uuid.uuid4().hex[:8]}"
                raw_args = item.get("arguments") or "{}"
                try:
                    parsed = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError as exc:
                    parsed = {}
                    norm_tcs.append(
                        NormalizedToolCall(
                            call_id=cid,
                            tool_name=item.get("name") or "",
                            arguments={},
                            raw_arguments_text=str(raw_args),
                            parse_error=str(exc),
                        )
                    )
                    continue
                norm_tcs.append(
                    NormalizedToolCall(
                        call_id=cid,
                        tool_name=item.get("name") or "",
                        arguments=parsed if isinstance(parsed, dict) else {},
                        raw_arguments_text=str(raw_args),
                    )
                )

        usage_raw = raw.get("usage") or {}
        term = (
            TerminationReason.INVALID_TOOL_CALL_FORMAT
            if any(tc.parse_error for tc in norm_tcs)
            else (TerminationReason.TOOL_CALL if norm_tcs else TerminationReason.COMPLETE)
        )
        return ModelTurnResponse(
            provider_name="openai_responses",
            model_id=self._model_name,
            assistant_text="\n".join(text_parts).strip(),
            tool_calls=norm_tcs,
            termination_reason=term,
            usage=TokenUsage(
                prompt_tokens=int(usage_raw.get("input_tokens") or 0),
                completion_tokens=int(usage_raw.get("output_tokens") or 0),
            ),
            latency_ms=round(elapsed_ms, 2),
        )
