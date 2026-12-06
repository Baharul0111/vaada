"""Configuration from environment variables (.env locally, Render env vars in production)."""
from __future__ import annotations

import datetime as dt
import os
import secrets
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "demo"
WEB = ROOT / "web"
IST = ZoneInfo("Asia/Kolkata")

try:  # local development only; never required in production
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except Exception:  # pragma: no cover
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


class Settings:
    def __init__(self) -> None:
        self.gemini_api_key = _env("GEMINI_API_KEY")
        self.owner_email = _env("OWNER_GOOGLE_EMAIL")
        self.google_client_id = _env("GOOGLE_OAUTH_CLIENT_ID")
        self.google_client_secret = _env("GOOGLE_OAUTH_CLIENT_SECRET")
        self.google_refresh_token = _env("GOOGLE_OAUTH_REFRESH_TOKEN")
        self.jira_base_url = _env("JIRA_BASE_URL").rstrip("/")
        self.jira_email = _env("JIRA_EMAIL")
        self.jira_api_token = _env("JIRA_API_TOKEN")
        self.jira_project_key = _env("JIRA_PROJECT_KEY", "VD")
        self.owner_passcode = _env("OWNER_PASSCODE")
        self.demo_attendee_emails = [
            e.strip().lower() for e in _env("DEMO_ATTENDEE_EMAILS").split(",") if e.strip()
        ]
        self.session_secret = _env("SESSION_SECRET") or secrets.token_hex(32)
        self.voice_enabled = _env("VAADA_VOICE_ENABLED", "true").lower() not in ("false", "0", "no", "off")
        self.db_path = _env("VAADA_DB_PATH", "/tmp/vaada.db")
        self.secure_cookies = _env("VAADA_SECURE_COOKIES", "true").lower() not in ("false", "0", "no")
        self.demo_anchor_override = _env("DEMO_ANCHOR")
        self.live_model_override = _env("LIVE_MODEL")
        self.flash_model_override = _env("FLASH_MODEL")
        self.lite_model_override = _env("LITE_MODEL")
        self.embed_model_override = _env("EMBED_MODEL")
        # free-tier protection
        self.max_voice_concurrent = int(_env("VAADA_MAX_VOICE_CONCURRENT", "2"))
        self.voice_session_seconds = int(_env("VAADA_VOICE_SESSION_SECONDS", "180"))
        self.max_voice_per_day = int(_env("VAADA_MAX_VOICE_PER_DAY", "30"))
        self.max_chat_per_day = int(_env("VAADA_MAX_CHAT_PER_DAY", "300"))
        self.rest_per_minute = int(_env("VAADA_REST_PER_MINUTE", "60"))
        self.max_paste_chars = 20_000
        self.reminder_interval_seconds = int(_env("VAADA_REMINDER_INTERVAL", "900"))
        self.owner_ingest_on_start = _env("VAADA_OWNER_INGEST_ON_START", "true").lower() not in ("false", "0", "no")

    @property
    def owner_configured(self) -> bool:
        return bool(self.owner_passcode)

    @property
    def google_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret and self.google_refresh_token)

    @property
    def jira_configured(self) -> bool:
        return bool(self.jira_base_url and self.jira_email and self.jira_api_token)


settings = Settings()


def demo_anchor(today: dt.date | None = None) -> dt.date:
    """Monday of the demo week. This week's Monday until Wednesday, otherwise next Monday,
    so the demo 'Thursday' is never in the past for real calendar bookings."""
    if settings.demo_anchor_override:
        return dt.date.fromisoformat(settings.demo_anchor_override)
    today = today or dt.datetime.now(IST).date()
    monday = today - dt.timedelta(days=today.weekday())
    return monday if today.weekday() <= 2 else monday + dt.timedelta(days=7)


def default_demo_now(anchor: dt.date | None = None) -> dt.datetime:
    """The demo clock starts on Monday 1:00 PM IST of the demo week."""
    a = anchor or demo_anchor()
    return dt.datetime.combine(a, dt.time(13, 0), IST)


def thursday_9am(anchor: dt.date | None = None) -> dt.datetime:
    a = anchor or demo_anchor()
    return dt.datetime.combine(a + dt.timedelta(days=3), dt.time(9, 0), IST)
