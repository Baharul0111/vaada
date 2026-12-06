"""One Gemini client for the whole service: retry + backoff on 429 and a friendly error."""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import numpy as np

from .settings import settings

log = logging.getLogger("vaada.gemini")


class QuotaBusy(Exception):
    """The free Gemini allowance is busy (429 after retries)."""

    message = "The free Gemini allowance is busy right now. Please try again in a minute."


def _is_quota(e: Exception) -> bool:
    s = str(e)
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    return code == 429 or "RESOURCE_EXHAUSTED" in s or "429" in s[:40]


def _is_transient(e: Exception) -> bool:
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    return code in (500, 502, 503, 504) or "UNAVAILABLE" in str(e) or "overloaded" in str(e).lower()


class GeminiAI:
    """Real Gemini calls. Tests swap this for a fake with the same methods."""

    def __init__(self, api_key: str | None = None, retries: int = 4) -> None:
        from google import genai

        self.genai = genai
        self.client = genai.Client(api_key=api_key or settings.gemini_api_key)
        self.retries = retries
        self._models: dict[str, str] | None = None

    @property
    def models(self) -> dict[str, str]:
        if self._models is None:
            from .models import select_models

            self._models = select_models(self.client)
        return self._models

    def _call(self, fn, *a, **kw):
        delay = 2.0
        for attempt in range(self.retries + 1):
            try:
                return fn(*a, **kw)
            except Exception as e:  # noqa: BLE001
                if attempt < self.retries and (_is_quota(e) or _is_transient(e)):
                    log.warning("Gemini busy (%s); retry in %.0fs", type(e).__name__, delay)
                    time.sleep(delay)
                    delay = min(delay * 2, 20)
                    continue
                if _is_quota(e):
                    raise QuotaBusy() from e
                raise

    def generate_json(self, prompt: str, schema: Any, model: str = "flash", system: str | None = None) -> Any:
        from google.genai import types

        cfg = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            system_instruction=system,
            temperature=0.1,
        )
        resp = self._call(self.client.models.generate_content, model=self.models[model], contents=prompt, config=cfg)
        if getattr(resp, "parsed", None) is not None:
            return resp.parsed
        return json.loads(resp.text)

    def generate_text(self, prompt: str, model: str = "flash", system: str | None = None) -> str:
        from google.genai import types

        cfg = types.GenerateContentConfig(system_instruction=system, temperature=0.4)
        resp = self._call(self.client.models.generate_content, model=self.models[model], contents=prompt, config=cfg)
        return (resp.text or "").strip()

    def embed(self, texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> np.ndarray:
        from google.genai import types

        out: list[list[float]] = []
        for i in range(0, len(texts), 50):
            batch = texts[i : i + 50]
            resp = self._call(
                self.client.models.embed_content,
                model=self.models["embed"],
                contents=batch,
                config=types.EmbedContentConfig(task_type=task, output_dimensionality=768),
            )
            out.extend(e.values for e in resp.embeddings)
        arr = np.array(out, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1
        return arr / norms


_ai: Any = None


def get_ai():
    global _ai
    if _ai is None:
        _ai = GeminiAI()
    return _ai


def set_ai(ai) -> None:
    global _ai
    _ai = ai
