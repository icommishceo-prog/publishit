"""LLM access layer.

Two backends sit behind a single :class:`LLMClient`:

* ``AnthropicBackend`` — real generation via the Claude API. Uses
  ``claude-opus-4-8`` with adaptive thinking and streaming (long chapters can
  exceed non-streaming HTTP timeouts).
* ``MockBackend`` — a deterministic, offline backend. Selected automatically
  when no API key is present (or when ``anthropic`` isn't installed), so the
  full pipeline still runs for tests and offline demos.

Every call may pass a ``fallback`` (a value or zero-arg callable). The real
backend uses it only if the API call fails; the mock backend always uses it.
This keeps the offline shapes next to the callers that know them.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

from .config import Settings


def _resolve_fallback(fallback: Any) -> Any:
    return fallback() if callable(fallback) else fallback


def _extract_json(text: str) -> Any:
    """Best-effort extraction of a JSON object/array from model text."""
    text = text.strip()
    # Strip code fences if present.
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Fall back to the first balanced {...} or [...] span.
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = text.find(open_ch)
        end = text.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("No parseable JSON found in model response")


class MockBackend:
    is_mock = True

    def complete(self, system: str, prompt: str, *, max_tokens: int, fallback: Any) -> str:
        if fallback is not None:
            return _resolve_fallback(fallback)
        # Deterministic, clearly-labeled placeholder prose.
        head = prompt.strip().splitlines()[0][:80] if prompt.strip() else "untitled"
        return (
            f"[mock prose] {head}\n\n"
            "The room was quiet. She thought about everything that had led here, "
            "and for a moment said nothing at all."
        )

    def complete_json(self, system: str, prompt: str, *, fallback: Any) -> Any:
        if fallback is None:
            raise ValueError("MockBackend.complete_json requires a fallback")
        return _resolve_fallback(fallback)


class AnthropicBackend:
    is_mock = False

    def __init__(self, settings: Settings):
        import anthropic  # imported lazily so the package works without it

        self._anthropic = anthropic
        self._client = anthropic.Anthropic(api_key=settings.api_key)
        self._settings = settings

    def _call(self, system: str, prompt: str, max_tokens: int) -> str:
        with self._client.messages.stream(
            model=self._settings.model,
            max_tokens=max_tokens,
            thinking={"type": "adaptive"},
            output_config={"effort": self._settings.effort},
            system=system,
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            message = stream.get_final_message()
        return "".join(b.text for b in message.content if b.type == "text").strip()

    def complete(self, system: str, prompt: str, *, max_tokens: int, fallback: Any) -> str:
        try:
            return self._call(system, prompt, max_tokens)
        except Exception:
            if fallback is not None:
                return _resolve_fallback(fallback)
            raise

    def complete_json(self, system: str, prompt: str, *, fallback: Any) -> Any:
        guard = system + "\n\nRespond with ONLY valid JSON. No prose, no code fences."
        try:
            return _extract_json(self._call(guard, prompt, max_tokens=8000))
        except Exception:
            if fallback is not None:
                return _resolve_fallback(fallback)
            raise


class LLMClient:
    """Front door used by the rest of the system."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()
        self.backend = self._make_backend(self.settings)

    @staticmethod
    def _make_backend(settings: Settings):
        if settings.use_mock or not settings.api_key:
            return MockBackend()
        try:
            return AnthropicBackend(settings)
        except Exception:
            # anthropic missing or client init failed — degrade gracefully.
            return MockBackend()

    @property
    def is_mock(self) -> bool:
        return getattr(self.backend, "is_mock", True)

    def complete(
        self,
        system: str,
        prompt: str,
        *,
        max_tokens: int = 4000,
        fallback: Any = None,
    ) -> str:
        return self.backend.complete(
            system, prompt, max_tokens=max_tokens, fallback=fallback
        )

    def complete_json(
        self,
        system: str,
        prompt: str,
        *,
        fallback: Any = None,
    ) -> Any:
        return self.backend.complete_json(system, prompt, fallback=fallback)
