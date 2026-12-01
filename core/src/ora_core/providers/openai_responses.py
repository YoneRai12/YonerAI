"""Text-only Responses protocol for the official OpenAI GPT-6 family."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from .contracts import ProviderError, ProviderRequest

GPT6_TEXT_MODELS = frozenset({
    "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-sol", "gpt-6.1-terra",
    "gpt-6-astra", "gpt-6-sol", "gpt-6-luna",
})


def is_official_openai_base(base_url: str | None) -> bool:
    if not base_url:
        return False
    try:
        parsed = urlparse(base_url.strip())
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.netloc.lower() in {"api.openai.com", "api.openai.com:443"}
        and parsed.path.rstrip("/") in {"", "/v1", "/v1/chat/completions", "/v1/responses"}
        and not parsed.params
        and not parsed.query
        and not parsed.fragment
    )


def responses_url_for_model(base_url: str | None, model: str) -> str | None:
    # A model name must never change the configured provider or destination.
    alias = re.sub(r"-[0-9]{4}-[0-9]{2}-[0-9]{2}$", "", model)
    if alias not in GPT6_TEXT_MODELS or not is_official_openai_base(base_url):
        return None
    assert base_url is not None
    parsed = urlparse(base_url.strip())
    return parsed._replace(path="/v1/responses").geturl()


def build_responses_payload(request: ProviderRequest, model: str) -> dict[str, object]:
    messages: list[dict[str, str]] = []
    if request.system:
        messages.append({"role": "developer", "content": request.system})
    if request.structured:
        messages.append({"role": "developer", "content": "Return a valid JSON object."})
    messages.append({"role": "user", "content": request.prompt})
    payload: dict[str, object] = {
        "model": model,
        "input": messages,
        "store": False,
        "stream": False,
    }
    if request.structured:
        payload["text"] = {"format": {"type": "json_object"}}
    return payload


def extract_responses_text(payload: dict[str, object]) -> str:
    if payload.get("status") != "completed":
        raise ProviderError("openai-compatible", "provider_bad_response", "Responses result was not completed.")
    output = payload.get("output")
    if not isinstance(output, list):
        raise ProviderError("openai-compatible", "provider_bad_response", "Responses result did not include output.")
    texts: list[str] = []
    for item in output:
        if not isinstance(item, dict):
            raise ProviderError("openai-compatible", "provider_bad_response", "Invalid Responses output item.")
        if item.get("type") == "reasoning":
            continue
        if item.get("type") != "message" or item.get("role") != "assistant":
            # No hosted tools or function execution is authorized by this text adapter.
            raise ProviderError("openai-compatible", "provider_bad_response", "Unsupported Responses output item.")
        if item.get("status") not in (None, "completed"):
            raise ProviderError("openai-compatible", "provider_bad_response", "Responses message was not completed.")
        content = item.get("content")
        if not isinstance(content, list):
            raise ProviderError("openai-compatible", "provider_bad_response", "Invalid Responses message content.")
        for part in content:
            if not isinstance(part, dict) or part.get("type") != "output_text":
                raise ProviderError("openai-compatible", "provider_bad_response", "Unsupported Responses message content.")
            value = part.get("text")
            if not isinstance(value, str):
                raise ProviderError("openai-compatible", "provider_bad_response", "Invalid Responses text.")
            texts.append(value)
    text = "".join(texts).strip()
    if not text:
        raise ProviderError("openai-compatible", "provider_bad_response", "Responses result did not include assistant text.")
    return text
