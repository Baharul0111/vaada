"""Pick the first available free-tier model from each preference list (architecture.md: Models)."""
from __future__ import annotations

import logging

from .settings import settings

log = logging.getLogger("vaada.models")

PREFERENCES = {
    "live": ["gemini-4-live", "gemini-3.8-live", "gemini-3.1-flash-live-preview"],
    "flash": ["gemini-3.5-flash", "gemini-3-flash-preview", "gemini-2.5-flash", "gemini-3.5-flash-lite"],
    "lite": ["gemini-3.1-flash-lite", "gemini-2.5-flash-lite"],
    "embed": ["gemini-embedding-001"],
}
# Runtime fail-over pool: each free-tier model has its own small daily quota (measured: 20 requests/day for
# gemini-3.5-flash), so when one is exhausted, overloaded or unavailable Vaada moves to the next one.
FAILOVER = {
    "flash": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash-lite"],
    "lite": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"],
}
OVERRIDES = {
    "live": settings.live_model_override,
    "flash": settings.flash_model_override,
    "lite": settings.lite_model_override,
    "embed": settings.embed_model_override,
}


def choose(available: set[str]) -> dict[str, str]:
    chosen = {}
    for role, prefs in PREFERENCES.items():
        if OVERRIDES.get(role):
            chosen[role] = OVERRIDES[role]
            continue
        pick = next((m for m in prefs if m in available), None)
        chosen[role] = pick or prefs[0]
    return chosen


def _answers(client, model: str, timeout_ms: int = 8000) -> bool:
    """Health probe: the model must answer a tiny prompt quickly (free-tier models can be listed yet
    unavailable to new keys, or overloaded)."""
    from google.genai import types

    try:
        r = client.models.generate_content(
            model=model, contents="Reply with the word ok.",
            config=types.GenerateContentConfig(http_options=types.HttpOptions(timeout=timeout_ms), max_output_tokens=400))
        return bool(r.candidates)
    except Exception as e:  # noqa: BLE001
        log.info("probe %s failed: %s", model, str(e)[:80])
        return False


def select_models(client, probe: bool = True, sink: set | None = None) -> dict[str, str]:
    available: set[str] = set()
    try:
        for m in client.models.list(config={"page_size": 200}):
            available.add(m.name.split("/", 1)[-1])
    except Exception as e:  # noqa: BLE001
        log.warning("models.list failed (%s); using first preferences", type(e).__name__)
    if sink is not None:
        sink |= available
    chosen = choose(available)
    if probe and not OVERRIDES.get("flash") and available:
        for m in [m for m in PREFERENCES["flash"] if m in available]:
            if _answers(client, m):
                chosen["flash"] = m
                break
    log.info("Selected models: %s", chosen)
    return chosen


def live_candidates(chosen_live: str) -> list[str]:
    prefs = PREFERENCES["live"]
    return [chosen_live] + [m for m in prefs if m != chosen_live]


def chain(role: str, chosen: str, available: set[str] | None = None) -> list[str]:
    out = [chosen]
    for m in FAILOVER.get(role, []):
        if m not in out and (not available or m in available):
            out.append(m)
    return out
