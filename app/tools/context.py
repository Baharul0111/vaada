"""Per-request context for tools: which store (sandbox session or owner), mode, demo clock, what the user said."""
from __future__ import annotations

import contextvars
import datetime as dt
from dataclasses import dataclass, field

from ..settings import IST, default_demo_now, demo_anchor
from ..store.sqlite_store import SqliteStore


@dataclass
class ToolContext:
    store: SqliteStore
    mode: str  # "owner" | "sandbox"
    session_id: str
    user_said: str = ""
    extras: dict = field(default_factory=dict)

    @property
    def owner(self) -> bool:
        return self.mode == "owner"

    def now(self) -> dt.datetime:
        v = self.store.get_setting("DEMO_NOW")
        if v:
            return dt.datetime.fromisoformat(v).astimezone(IST)
        return default_demo_now(self.anchor())

    def anchor(self) -> dt.date:
        v = self.store.get_setting("anchor")
        return dt.date.fromisoformat(v) if v else demo_anchor()


_ctx: contextvars.ContextVar[ToolContext | None] = contextvars.ContextVar("vaada_tool_ctx", default=None)


def set_ctx(ctx: ToolContext):
    return _ctx.set(ctx)


def reset_ctx(token) -> None:
    _ctx.reset(token)


def ctx() -> ToolContext:
    c = _ctx.get()
    if c is None:
        raise RuntimeError("No tool context set")
    return c
