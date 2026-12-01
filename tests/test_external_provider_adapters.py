from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest


def _prepare_core_path() -> None:
    core_src = Path(__file__).resolve().parents[1] / "core" / "src"
    if str(core_src) not in sys.path:
        sys.path.insert(0, str(core_src))


class _FakeHTTPResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def test_anthropic_adapter_requires_env_and_redacts_key() -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderError, ProviderRequest
    from ora_core.providers.anthropic import AnthropicProviderAdapter

    pseudo_key = "redaction-fixture-key"
    adapter = AnthropicProviderAdapter({"YONERAI_ANTHROPIC_API_KEY": pseudo_key})
    status = adapter.status().to_public_dict()

    assert status["available"] is True
    assert status["env_status"]["YONERAI_ANTHROPIC_API_KEY"] == "present_redacted"
    assert pseudo_key not in json.dumps(status)
    with pytest.raises(ProviderError) as exc_info:
        adapter.generate(ProviderRequest(prompt="hello"), allow_live_call=True)
    public = exc_info.value.to_public_dict()
    assert public["code"] == "live_provider_env_not_enabled"
    assert pseudo_key not in json.dumps(public)


def test_anthropic_live_request_shape_and_response(monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderRequest
    from ora_core.providers.anthropic import AnthropicProviderAdapter

    seen: dict[str, object] = {}

    def fake_urlopen(request: object, timeout: float) -> _FakeHTTPResponse:
        seen["timeout"] = timeout
        seen["url"] = request.full_url
        seen["headers"] = dict(request.header_items())
        seen["payload"] = json.loads(request.data.decode("utf-8"))
        return _FakeHTTPResponse(
            {
                "type": "message",
                "model": "claude-test",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "anthropic reply"}],
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    adapter = AnthropicProviderAdapter(
        {
            "YONERAI_ANTHROPIC_API_KEY": "redaction-fixture-key",
            "YONERAI_ANTHROPIC_LIVE": "1",
            "YONERAI_ANTHROPIC_BASE_URL": "https://api.example.invalid",
            "YONERAI_ANTHROPIC_MODEL": "claude-test",
        }
    )
    response = adapter.generate(ProviderRequest(prompt="hello", system="be terse"), allow_live_call=True)

    assert seen["url"] == "https://api.example.invalid/v1/messages"
    assert seen["payload"] == {
        "model": "claude-test",
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": "hello"}],
        "system": "be terse",
    }
    headers = {str(key).lower(): value for key, value in seen["headers"].items()}
    assert headers["x-api-key"] == "redaction-fixture-key"
    assert headers["anthropic-version"] == "2023-06-01"
    assert response.provider == "anthropic"
    assert response.output_text == "anthropic reply"


def test_gemini_adapter_requires_env_and_redacts_key() -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderError, ProviderRequest
    from ora_core.providers.gemini import GeminiProviderAdapter

    pseudo_key = "redaction-fixture-key"
    adapter = GeminiProviderAdapter({"YONERAI_GEMINI_API_KEY": pseudo_key})
    status = adapter.status().to_public_dict()

    assert status["available"] is True
    assert status["env_status"]["YONERAI_GEMINI_API_KEY"] == "present_redacted"
    assert pseudo_key not in json.dumps(status)
    with pytest.raises(ProviderError) as exc_info:
        adapter.generate(ProviderRequest(prompt="hello"), allow_live_call=True)
    public = exc_info.value.to_public_dict()
    assert public["code"] == "live_provider_env_not_enabled"
    assert pseudo_key not in json.dumps(public)


def test_provider_setup_external_subagent_capability_requires_live_opt_in() -> None:
    _prepare_core_path()
    from ora_core.providers import build_provider_setup_report

    report = build_provider_setup_report({"YONERAI_ANTHROPIC_API_KEY": "redaction-fixture-key"})
    providers = {item["provider_id"]: item for item in report["providers"]}
    anthropic = providers["anthropic"]

    assert anthropic["setup_status"] == "live_opt_in_required"
    assert anthropic["capabilities"]["chat"] is True
    assert anthropic["capabilities"]["safe_for_subagents"] is False
    assert anthropic["capabilities"]["subagent_fallback_reason"] == "live_opt_in_required"
    assert "redaction-fixture-key" not in json.dumps(anthropic)


def test_gemini_live_request_shape_and_response(monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderRequest
    from ora_core.providers.gemini import GeminiProviderAdapter

    seen: dict[str, object] = {}

    def fake_urlopen(request: object, timeout: float) -> _FakeHTTPResponse:
        seen["timeout"] = timeout
        seen["url"] = request.full_url
        seen["headers"] = dict(request.header_items())
        seen["payload"] = json.loads(request.data.decode("utf-8"))
        return _FakeHTTPResponse(
            {
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {"parts": [{"text": "gemini reply"}]},
                    }
                ]
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    adapter = GeminiProviderAdapter(
        {
            "YONERAI_GEMINI_API_KEY": "redaction-fixture-key",
            "YONERAI_GEMINI_LIVE": "1",
            "YONERAI_GEMINI_BASE_URL": "https://generativelanguage.example.invalid/v1beta",
            "YONERAI_GEMINI_MODEL": "gemini-test",
        }
    )
    response = adapter.generate(ProviderRequest(prompt="hello", structured=True, system="be terse"), allow_live_call=True)

    assert seen["url"] == "https://generativelanguage.example.invalid/v1beta/models/gemini-test:generateContent"
    assert seen["payload"] == {
        "contents": [{"role": "user", "parts": [{"text": "hello"}]}],
        "systemInstruction": {"parts": [{"text": "be terse"}]},
        "generationConfig": {"responseMimeType": "application/json"},
    }
    headers = {str(key).lower(): value for key, value in seen["headers"].items()}
    assert headers["x-goog-api-key"] == "redaction-fixture-key"
    assert response.provider == "gemini"
    assert response.output_text == "gemini reply"
    assert response.finish_reason == "stop"


def test_execution_spine_external_provider_requires_live_without_http(monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare_core_path()
    from ora_core.execution import execute_task
    from ora_core.providers import build_default_provider_registry

    registry = build_default_provider_registry({"YONERAI_ANTHROPIC_API_KEY": "redaction-fixture-key"})
    result = execute_task("summarize public docs", mode="self-host", provider="anthropic", registry=registry).to_public_dict()

    assert result["ok"] is False
    assert result["error"]["code"] == "live_required"
    assert result["live_call_performed"] is False
    assert "redaction-fixture-key" not in json.dumps(result)


def test_execution_spine_external_provider_live_uses_adapter(monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare_core_path()
    from ora_core.execution import execute_task
    from ora_core.providers import build_default_provider_registry

    def fake_urlopen(request: object, timeout: float) -> _FakeHTTPResponse:
        return _FakeHTTPResponse(
            {
                "type": "message",
                "model": "claude-sonnet-5-5",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "execution reply"}],
            }
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    registry = build_default_provider_registry(
        {
            "YONERAI_ANTHROPIC_API_KEY": "redaction-fixture-key",
            "YONERAI_ANTHROPIC_LIVE": "1",
        }
    )
    result = execute_task("summarize public docs", mode="self-host", provider="anthropic", live=True, registry=registry).to_public_dict()

    assert result["ok"] is True
    assert result["response"]["provider"] == "anthropic"
    assert result["response"]["model"] == "claude-sonnet-5-5"
    assert result["response"]["output_text"] == "execution reply"
    assert result["live_call_performed"] is True
    assert "redaction-fixture-key" not in json.dumps(result)


@pytest.mark.skipif(
    not (
        __import__("os").getenv("YONERAI_ANTHROPIC_LIVE_TEST") == "1"
        and __import__("os").getenv("YONERAI_ANTHROPIC_LIVE") == "1"
        and __import__("os").getenv("YONERAI_ANTHROPIC_API_KEY")
    ),
    reason="Anthropic live provider test is explicitly opt-in",
)
def test_anthropic_live_opt_in_smoke() -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderRequest, build_default_provider_registry

    response = build_default_provider_registry().resolve("anthropic").generate(
        ProviderRequest(prompt="Reply with the word ok."),
        allow_live_call=True,
    )

    assert response.provider == "anthropic"
    assert response.output_text


@pytest.mark.skipif(
    not (
        __import__("os").getenv("YONERAI_GEMINI_LIVE_TEST") == "1"
        and __import__("os").getenv("YONERAI_GEMINI_LIVE") == "1"
        and __import__("os").getenv("YONERAI_GEMINI_API_KEY")
    ),
    reason="Gemini live provider test is explicitly opt-in",
)
def test_gemini_live_opt_in_smoke() -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderRequest, build_default_provider_registry

    response = build_default_provider_registry().resolve("gemini").generate(
        ProviderRequest(prompt="Reply with the word ok."),
        allow_live_call=True,
    )

    assert response.provider == "gemini"
    assert response.output_text


@pytest.mark.parametrize("model", [
    "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-sol", "gpt-6.1-terra",
    "gpt-6-astra", "gpt-6-sol", "gpt-6-luna",
])
def test_gpt6_responses_text_contract(monkeypatch: pytest.MonkeyPatch, model: str) -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderRequest
    from ora_core.providers.openai_compatible import OpenAICompatibleProviderAdapter

    seen = []

    def fake_urlopen(request, timeout):
        seen.append((request.full_url, json.loads(request.data)))
        return _FakeHTTPResponse({
            "status": "completed",
            "output": [
                {"type": "reasoning", "summary": [{"text": "not an answer"}]},
                {"type": "message", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": "{}"}]},
            ],
        })

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    adapter = OpenAICompatibleProviderAdapter({
        "YONERAI_OPENAI_COMPATIBLE_BASE_URL": "https://api.openai.com/v1",
        "YONERAI_OPENAI_COMPATIBLE_MODEL": model,
        "YONERAI_OPENAI_COMPATIBLE_API_KEY": "redaction-fixture-key",
        "YONERAI_OPENAI_COMPATIBLE_LIVE": "1",
    })
    result = adapter.generate(ProviderRequest(prompt="hello", system="be terse", structured=True), allow_live_call=True)
    assert result.model == model
    assert result.output_text == "{}"
    assert seen == [("https://api.openai.com/v1/responses", {
        "model": model,
        "input": [
            {"role": "developer", "content": "be terse"},
            {"role": "developer", "content": "Return a valid JSON object."},
            {"role": "user", "content": "hello"},
        ],
        "store": False,
        "stream": False,
        "text": {"format": {"type": "json_object"}},
    })]


@pytest.mark.parametrize("payload", [
    {"status": "incomplete", "output": []},
    {"status": "completed", "output": [{"type": "function_call", "name": "fixture"}]},
    {"status": "completed", "output": [{"type": "reasoning"}]},
    {"status": "completed", "output": [{"type": "message", "role": "assistant",
     "content": [{"type": "refusal", "refusal": "fixture"}]}]},
])
def test_gpt6_responses_rejects_non_text_or_incomplete_result(payload) -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderError
    from ora_core.providers.openai_responses import extract_responses_text

    with pytest.raises(ProviderError) as exc_info:
        extract_responses_text(payload)
    assert exc_info.value.to_public_dict()["code"] == "provider_bad_response"


@pytest.mark.parametrize("base_url", [
    "https://api.x.ai/v1", "https://openrouter.ai/api/v1",
    "https://api.openai.com.example.invalid/v1", "http://api.openai.com/v1",
    "https://api.openai.com@other.example.invalid/v1",
])
def test_gpt6_model_does_not_choose_a_different_provider(base_url: str) -> None:
    _prepare_core_path()
    from ora_core.providers.openai_responses import responses_url_for_model

    assert responses_url_for_model(base_url, "gpt-6.2-astra") is None


def test_gpt6_live_opt_in_remains_required(monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderError, ProviderRequest
    from ora_core.providers.openai_compatible import OpenAICompatibleProviderAdapter

    def unexpected_network(*args, **kwargs):
        pytest.fail("network must not be attempted")

    monkeypatch.setattr("urllib.request.urlopen", unexpected_network)
    adapter = OpenAICompatibleProviderAdapter({
        "YONERAI_OPENAI_COMPATIBLE_BASE_URL": "https://api.openai.com/v1",
        "YONERAI_OPENAI_COMPATIBLE_API_KEY": "redaction-fixture-key",
        "YONERAI_OPENAI_COMPATIBLE_MODEL": "gpt-6.2-sol",
    })
    for allow_live_call in (False, True):
        with pytest.raises(ProviderError):
            adapter.generate(ProviderRequest(prompt="hello"), allow_live_call=allow_live_call)


@pytest.mark.parametrize(("provider", "env_key", "model"), [
    ("openai-compatible", "YONERAI_OPENAI_COMPATIBLE_MODEL", "gpt-6.2-astra"),
    ("openai-compatible", "YONERAI_OPENAI_COMPATIBLE_MODEL", "grok-4.7"),
    ("openai-compatible", "YONERAI_OPENAI_COMPATIBLE_MODEL", "vendor/model"),
    ("anthropic", "YONERAI_ANTHROPIC_MODEL", "claude-fable-5-2"),
    ("anthropic", "YONERAI_ANTHROPIC_MODEL", "claude-opus-5-5"),
    ("anthropic", "YONERAI_ANTHROPIC_MODEL", "claude-sonnet-5-5"),
    ("anthropic", "YONERAI_ANTHROPIC_MODEL", "claude-haiku-5-5"),
    ("gemini", "YONERAI_GEMINI_MODEL", "gemini-4-carbon"),
    ("gemini", "YONERAI_GEMINI_MODEL", "gemini-4-argon"),
    ("gemini", "YONERAI_GEMINI_MODEL", "gemini-4-neon"),
    ("gemini", "YONERAI_GEMINI_MODEL", "gemini-4-hydrogen"),
])
def test_public_planner_respects_configured_model(provider: str, env_key: str, model: str) -> None:
    _prepare_core_path()
    from ora_core.planning.provider_selection import select_provider_for_task
    from ora_core.planning.task_classifier import classify_task
    from ora_core.providers import build_default_provider_registry

    registry = build_default_provider_registry({
        env_key: model,
        "YONERAI_OPENAI_COMPATIBLE_BASE_URL": "https://api.example.invalid/v1",
    })
    selected = select_provider_for_task(classify_task("hello"), mode="self-host",
                                        provider_preference=provider, registry=registry)
    assert selected.provider_id == provider
    assert selected.model_id == model
    assert selected.provider_available is False
    private = select_provider_for_task(classify_task("read my local file"), mode="self-host",
                                       provider_preference=provider, registry=registry)
    assert private.approval_required is True
    assert private.external_provider_allowed is False
    assert private.model_id != model


@pytest.mark.parametrize(("provider", "expected"), [
    ("openai-compatible", ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol")),
    ("anthropic", ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5")),
    ("gemini", ("gemini-4-hydrogen", "gemini-4-neon", "gemini-4-argon")),
])
def test_official_public_text_tier_defaults(provider: str, expected: tuple[str, ...]) -> None:
    _prepare_core_path()
    from ora_core.planning.provider_selection import select_provider_for_task
    from ora_core.planning.task_classifier import classify_task
    from ora_core.providers import build_default_provider_registry

    registry = build_default_provider_registry({
        "YONERAI_OPENAI_COMPATIBLE_BASE_URL": "https://api.openai.com/v1",
    })
    selected = tuple(
        select_provider_for_task(classify_task(prompt), mode="self-host",
                                 provider_preference=provider, registry=registry).model_id
        for prompt in ("hello", "summarize public docs", "write Python code")
    )
    assert selected == expected
    auto = select_provider_for_task(classify_task("hello"), mode="self-host", registry=registry)
    assert auto.provider_id == "mock"


def test_gemini_4_thoughts_are_not_output_text() -> None:
    _prepare_core_path()
    from ora_core.providers import ProviderError
    from ora_core.providers.gemini import _extract_gemini_text

    def response(parts):
        return {"candidates": [{"content": {"parts": parts}}]}

    thought = {"text": "not an answer", "thought": True}
    assert _extract_gemini_text(response([thought, {"text": "answer"}])) == "answer"
    with pytest.raises(ProviderError):
        _extract_gemini_text(response([thought]))


def test_configured_grok_model_reaches_compatible_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    _prepare_core_path()
    from ora_core.execution import execute_task
    from ora_core.providers import build_default_provider_registry

    def fake_urlopen(request, timeout):
        assert request.full_url == "https://api.x.ai/v1/chat/completions"
        assert json.loads(request.data)["model"] == "grok-4.7"
        return _FakeHTTPResponse({"choices": [{"message": {"content": "fixture"}}]})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    registry = build_default_provider_registry({
        "YONERAI_OPENAI_COMPATIBLE_BASE_URL": "https://api.x.ai/v1",
        "YONERAI_OPENAI_COMPATIBLE_API_KEY": "redaction-fixture-key",
        "YONERAI_OPENAI_COMPATIBLE_MODEL": "grok-4.7",
        "YONERAI_OPENAI_COMPATIBLE_LIVE": "1",
    })
    result = execute_task("hello", mode="self-host", provider="openai-compatible", live=True, registry=registry)
    assert result.ok is True
    assert result.response["model"] == "grok-4.7"
