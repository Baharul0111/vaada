"""Owner's Google account via the OAuth refresh token (Gmail + Calendar REST)."""
from __future__ import annotations

from functools import lru_cache

from ..settings import settings

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]


@lru_cache(maxsize=1)
def session():
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials

    if not settings.google_configured:
        raise RuntimeError("Google OAuth is not configured")
    creds = Credentials(
        token=None,
        refresh_token=settings.google_refresh_token,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    return AuthorizedSession(creds)
