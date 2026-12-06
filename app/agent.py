"""ADK text agent 'vaada' for typed chat (same tools and instruction as the voice path).
Run locally with:  adk web app  (exposes root_agent)."""
from __future__ import annotations

import os
import uuid

from .settings import settings
from .tools import core
from .tools.declarations import SYSTEM_INSTRUCTION

os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "FALSE")
if settings.gemini_api_key:
    os.environ.setdefault("GOOGLE_API_KEY", settings.gemini_api_key)


# Thin wrappers with plain signatures + docstrings so ADK builds clean function schemas.
def get_plan(person: str = "me", day: str = "today") -> dict:
    """Ranked task plan (most important first) with owner, due date, priority and sources. person: 'me', a name, or 'team'."""
    return core.get_plan(person, day)


def get_context(question: str) -> dict:
    """Look up facts in Vaada's work memory (tasks, decisions, owners, blocked work, due dates, conflicts) with sources."""
    return core.get_context(question)


def replan_for_p0(issue_key: str) -> dict:
    """Re-plan for an urgent P0 Jira issue: what slips, who is affected; prepares heads-up drafts as approval cards."""
    return core.replan_for_p0(issue_key)


def propose_meeting(topic: str, attendees: list[str], window: str = "Thursday") -> dict:
    """Find the first free 30-minute slot (10:00-18:00 IST) and prepare a calendar booking approval card."""
    return core.propose_meeting(topic, attendees, window)


def draft_message(to: str, intent: str, kind: str = "email") -> dict:
    """Write an email (kind='email') or chat message in the owner's style as an approval card. Never sends."""
    return core.draft_message(kind, to, intent)


def propose_action(type: str, task: str = "", new_due: str = "", jira_key: str = "", text: str = "") -> dict:  # noqa: A002
    """Prepare an approval card. type: 'date_change' (task, new_due), 'jira_comment' (jira_key, text) or 'mark_done' (task)."""
    return core.propose_action(type, {"task": task, "new_due": new_due, "jira_key": jira_key, "text": text})


def confirm_action(approval_id: str = "latest") -> dict:
    """Execute an approval card ONLY after the user explicitly said yes. approval_id from the card, or 'latest'."""
    return core.confirm_action(approval_id)


def skip_action(approval_id: str = "latest") -> dict:
    """Skip an approval card because the user said no or skip."""
    return core.skip_action(approval_id)


def list_reminders() -> dict:
    """Reminders for tasks due within a day and follow-ups for tasks nobody mentioned for two days."""
    return core.list_reminders()


TOOL_FUNCS = [get_plan, get_context, replan_for_p0, propose_meeting, draft_message, propose_action, confirm_action,
              skip_action, list_reminders]


def build_agent(model: str):
    from google.adk.agents import LlmAgent

    return LlmAgent(name="vaada", model=model, instruction=SYSTEM_INSTRUCTION, tools=TOOL_FUNCS,
                    description="Vaada: voice knowledge and decision agent for a software team")


class ChatAgent:
    """Typed chat through the ADK agent. Fails over to the next free-tier model when one is exhausted."""

    def __init__(self, model: str, ai=None) -> None:
        from google.adk.sessions import InMemorySessionService

        self.ai = ai
        self.sessions = InMemorySessionService()
        self._build(model)

    def _build(self, model: str) -> None:
        from google.adk.runners import Runner

        self.model = model
        self.agent = build_agent(model)
        self.runner = Runner(app_name="vaada", agent=self.agent, session_service=self.sessions)

    async def ask(self, session_key: str, text: str) -> dict:
        last = None
        for _ in range(3):
            if self.ai is not None:
                try:
                    want = self.ai.model_for("flash")
                except Exception:  # noqa: BLE001
                    break
                if want != self.model:
                    self._build(want)
            try:
                return await self._ask(session_key, text)
            except Exception as e:  # noqa: BLE001
                s = str(e)
                if self.ai is None or not any(k in s for k in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "NOT_FOUND", "DEADLINE")):
                    raise
                last = e
                daily = "PerDay" in s or "per day" in s.lower()
                self.ai.mark_exhausted(self.model, 6 * 3600 if daily else 120)
        from .gemini import QuotaBusy

        raise QuotaBusy() from last

    async def _ask(self, session_key: str, text: str) -> dict:
        from google.genai import types

        s = await self.sessions.get_session(app_name="vaada", user_id=session_key, session_id=session_key)
        if s is None:
            await self.sessions.create_session(app_name="vaada", user_id=session_key, session_id=session_key)
        msg = types.Content(role="user", parts=[types.Part(text=text)])
        answer, tools_used = "", []
        async for ev in self.runner.run_async(user_id=session_key, session_id=session_key, new_message=msg,
                                              invocation_id="inv-" + uuid.uuid4().hex[:8]):
            for fc in ev.get_function_calls() or []:
                tools_used.append(fc.name)
            if ev.is_final_response() and ev.content and ev.content.parts:
                answer = "".join(p.text or "" for p in ev.content.parts if not getattr(p, "thought", False)).strip()
        return {"answer": answer, "tools": tools_used, "model": self.model}

    async def forget(self, session_key: str) -> None:
        try:
            await self.sessions.delete_session(app_name="vaada", user_id=session_key, session_id=session_key)
        except Exception:  # noqa: BLE001
            pass


def _root():
    from .models import PREFERENCES

    return build_agent(settings.flash_model_override or PREFERENCES["flash"][0])


root_agent = None
try:  # for `adk web`
    root_agent = _root()
except Exception:  # pragma: no cover
    root_agent = None
