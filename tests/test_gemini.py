"""JSON parsing, retries, and secret redaction."""

import json

import pytest

from deepmind_autopilot.ai.gemini import GeminiClient, bound_text, parse_json_object
from deepmind_autopilot.utils.config import settings_from_env
from deepmind_autopilot.utils.errors import GeminiError, RateLimitError
from deepmind_autopilot.utils.redact import redact


def test_json_parsing_and_truncation():
    payload = parse_json_object('```json\n{"summary": "Attention weighs tokens."}\n```')
    assert payload["summary"].startswith("Attention")
    with pytest.raises(GeminiError):
        parse_json_object("not json")
    clipped = bound_text("abcdef", 3)
    assert clipped.startswith("abc")
    assert "truncated" in clipped


def test_retries_then_reports_rate_limit(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    delays = []

    def transport(_system, _user, _tokens):
        raise RateLimitError("429 resource_exhausted")

    client = GeminiClient(
        settings_from_env(tmp_path),
        transport=transport,
        sleeper=delays.append,
        jitter=lambda: 0,
    )
    with pytest.raises(RateLimitError):
        client.complete_json(system="sys", user="hello", max_output_tokens=20, required=("summary",))
    assert len(delays) == client.settings.gemini_max_retries - 1


def test_malformed_json_is_not_retried_forever(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    calls = {"n": 0}

    def transport(_system, _user, _tokens):
        calls["n"] += 1
        return "hello"

    client = GeminiClient(settings_from_env(tmp_path), transport=transport, sleeper=lambda _delay: None)
    with pytest.raises(GeminiError):
        client.complete_json(system="sys", user="hello", max_output_tokens=20, required=("summary",))
    assert calls["n"] == 1


def test_successful_structured_response(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    def transport(_system, _user, _tokens):
        return json.dumps({"summary": "Connection check"})

    client = GeminiClient(settings_from_env(tmp_path), transport=transport)
    payload = client.complete_json(system="sys", user="hello", max_output_tokens=20, required=("summary",))
    assert payload["summary"] == "Connection check"


def test_secrets_are_redacted():
    leaked = redact("request failed api_key=AIzaSyA123456789012345678901234")
    assert "AIza" not in leaked
    assert "[redacted]" in leaked
