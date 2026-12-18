from dataclasses import replace

from deepmind_autopilot.ai.gemini import GeminiClient, parse_json_object
from deepmind_autopilot.utils.config import settings_from_env


def test_parse_json_object_handles_fence() -> None:
    assert parse_json_object('```json\n{"summary":"ok"}\n```') == {"summary": "ok"}


def test_gemini_retries_timeout(tmp_path) -> None:
    settings = replace(settings_from_env(tmp_path), gemini_api_key="test")
    calls = []

    def transport(_system, _user, _tokens):
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError("timed out")
        return '{"summary":"ok"}'

    client = GeminiClient(settings, transport=transport, sleeper=lambda _seconds: None)
    result = client.complete_json(
        system="test",
        user="context",
        max_output_tokens=20,
        required=("summary",),
    )
    assert result["summary"] == "ok"
    assert len(calls) == 2
