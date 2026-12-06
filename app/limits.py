"""Free-tier protection: voice session caps, daily limits, per-IP REST rate limit."""
from __future__ import annotations

import datetime as dt
import threading
import time
import uuid
from collections import defaultdict, deque

from .settings import IST, settings


class VoiceLimiter:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.active: dict[str, float] = {}  # voice session id -> expiry (monotonic)
        self.day = dt.datetime.now(IST).date()
        self.count = 0

    def _roll(self) -> None:
        today = dt.datetime.now(IST).date()
        if today != self.day:
            self.day, self.count = today, 0
        now = time.monotonic()
        self.active = {k: v for k, v in self.active.items() if v > now}

    def start(self) -> tuple[str | None, str | None]:
        with self.lock:
            self._roll()
            if not settings.voice_enabled:
                return None, "Voice is switched off right now. You can still type your question."
            if self.count >= settings.max_voice_per_day:
                return None, "Today's free voice allowance is used up. Please type instead, or try again tomorrow."
            if len(self.active) >= settings.max_voice_concurrent:
                return None, "Two voice conversations are already running on the free tier. Please try again in a minute, or type instead."
            sid = uuid.uuid4().hex[:12]
            self.active[sid] = time.monotonic() + settings.voice_session_seconds + 30
            self.count += 1
            return sid, None

    def end(self, sid: str) -> None:
        with self.lock:
            self.active.pop(sid, None)

    def status(self) -> dict:
        with self.lock:
            self._roll()
            return {"active": len(self.active), "today": self.count, "max_concurrent": settings.max_voice_concurrent,
                    "max_per_day": settings.max_voice_per_day, "enabled": settings.voice_enabled}


class RateLimiter:
    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and q[0] < now - 60:
                q.popleft()
            if len(q) >= self.per_minute:
                return False
            q.append(now)
            if len(self.hits) > 5000:
                self.hits.clear()
            return True


class DailyCounter:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.day = dt.datetime.now(IST).date()
        self.count = 0
        self.lock = threading.Lock()

    def take(self) -> bool:
        with self.lock:
            today = dt.datetime.now(IST).date()
            if today != self.day:
                self.day, self.count = today, 0
            if self.count >= self.limit:
                return False
            self.count += 1
            return True


voice = VoiceLimiter()
rest = RateLimiter(settings.rest_per_minute)
chat_daily = DailyCounter(settings.max_chat_per_day)
