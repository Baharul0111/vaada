"""Ephemeral tokens for the browser's direct Gemini Live session (the API key never leaves the server)."""
from __future__ import annotations

import datetime as dt
import logging

from .models import live_candidates
from .settings import settings
from .tools.declarations import DECLARATIONS, SYSTEM_INSTRUCTION

log = logging.getLogger("vaada.live")
_working_model: str | None = None


def live_config(types):
    return types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        system_instruction=SYSTEM_INSTRUCTION,
        tools=[types.Tool(function_declarations=[
            types.FunctionDeclaration(name=d["name"], description=d["description"], parameters_json_schema=d["parameters"])
            for d in DECLARATIONS])],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name="Kore"))),
    )


def mint(ai) -> dict:
    """Create a single-use token (4 min expiry, 1 min start window) locked to model, instruction and tools."""
    global _working_model
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key, http_options={"api_version": "v1alpha"})
    models = live_candidates(_working_model or ai.models["live"])
    last_err = None
    for model in models:
        now = dt.datetime.now(dt.timezone.utc)
        try:
            tok = client.auth_tokens.create(config=types.CreateAuthTokenConfig(
                uses=1,
                expire_time=now + dt.timedelta(minutes=4),
                new_session_expire_time=now + dt.timedelta(minutes=1),
                live_connect_constraints=types.LiveConnectConstraints(model=model, config=live_config(types)),
                http_options={"api_version": "v1alpha"},
            ))
            _working_model = model
            return {"token": tok.name, "model": model}
        except Exception as e:  # noqa: BLE001
            last_err = e
            log.warning("token for %s failed: %s", model, type(e).__name__)
    raise RuntimeError(f"No live model accepted an ephemeral token: {type(last_err).__name__}")


def mark_model_failed(model: str) -> None:
    global _working_model
    cands = live_candidates(model)
    _working_model = cands[1] if len(cands) > 1 else None
