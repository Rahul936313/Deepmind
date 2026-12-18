"""Gemini JSON client with timeout, retry, and cost limits."""

from __future__ import annotations

import json
import random
import re
import time
from collections.abc import Callable
from typing import Any

from deepmind_autopilot.utils.config import Settings
from deepmind_autopilot.utils.errors import GeminiError, RateLimitError

Transport = Callable[[str, str, int], str]


def bound_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n\n[truncated for cost control]"


def parse_json_object(text: str) -> dict[str, Any]:
    raw = text.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start < 0 or end <= start:
            raise GeminiError("Gemini did not return JSON")
        try:
            value = json.loads(raw[start : end + 1])
        except json.JSONDecodeError as exc:
            raise GeminiError("Gemini returned malformed JSON") from exc
    if not isinstance(value, dict):
        raise GeminiError("Gemini JSON was not an object")
    return value


def clamp_confidence(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, number))


class GeminiClient:
    def __init__(
        self,
        settings: Settings,
        transport: Transport | None = None,
        sleeper: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = lambda: random.uniform(0, 0.25),
    ) -> None:
        self.settings = settings
        self._transport = transport
        self._sleeper = sleeper
        self._jitter = jitter

    @property
    def configured(self) -> bool:
        return self.settings.gemini_configured or self._transport is not None

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        max_output_tokens: int,
        required: tuple[str, ...] = (),
    ) -> dict[str, Any]:
        if not self.settings.gemini_configured and self._transport is None:
            raise GeminiError("Set GEMINI_API_KEY in .env before using Gemini")
        bounded = bound_text(user, self.settings.gemini_max_input_chars)
        attempts = self.settings.gemini_max_retries
        last_error: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                raw = self._generate(system, bounded, max_output_tokens)
                payload = parse_json_object(raw)
                missing = [key for key in required if key not in payload]
                if missing:
                    raise GeminiError(f"Gemini JSON missed keys: {', '.join(missing)}")
                return payload
            except (TimeoutError, GeminiError, RateLimitError) as exc:
                last_error = exc
                retryable = _retryable(exc)
                if attempt >= attempts or not retryable:
                    if _rate_limited(exc):
                        raise RateLimitError("Gemini rate limit persisted after retries") from exc
                    if isinstance(exc, GeminiError):
                        raise
                    raise GeminiError(str(exc)) from exc
                delay = min(8.0, 2 ** (attempt - 1)) + self._jitter()
                self._sleeper(delay)
        raise GeminiError(str(last_error or "Gemini request failed"))

    def _generate(self, system: str, user: str, max_output_tokens: int) -> str:
        if self._transport is not None:
            return self._transport(system, user, max_output_tokens)
        return self._sdk_generate(system, user, max_output_tokens)

    def _sdk_generate(self, system: str, user: str, max_output_tokens: int) -> str:
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise GeminiError(
                "The google-genai package is not installed. Run: python -m pip install google-genai"
            ) from exc
        timeout_ms = int(self.settings.gemini_timeout_seconds * 1000)
        client = genai.Client(
            api_key=self.settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        try:
            response = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.2,
                    max_output_tokens=max_output_tokens,
                    response_mime_type="application/json",
                ),
            )
        except TimeoutError as exc:
            raise GeminiError("Gemini request timed out") from exc
        except Exception as exc:
            if _rate_limited(exc):
                raise RateLimitError(str(exc)) from exc
            if _retryable(exc):
                raise GeminiError(str(exc)) from exc
            raise GeminiError(f"Gemini request failed: {exc}") from exc
        text = getattr(response, "text", None) or ""
        if not text.strip():
            raise GeminiError("Gemini returned an empty response")
        return text


def _rate_limited(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code == 429:
        return True
    text = str(exc).lower()
    return "429" in text or "resource_exhausted" in text or "rate limit" in text


def _retryable(exc: Exception) -> bool:
    if isinstance(exc, RateLimitError) or _rate_limited(exc):
        return True
    if isinstance(exc, TimeoutError) or "timed out" in str(exc).lower() or "timeout" in str(exc).lower():
        return True
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in {408, 500, 502, 503, 504}:
        return True
    text = str(exc).lower()
    return any(token in text for token in ("unavailable", "deadline", "503", "502", "500"))
