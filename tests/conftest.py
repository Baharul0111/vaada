"""Test fixtures. Unit tests use a fake Gemini and fake Google/Jira clients (fast, free, deterministic).
Tests marked `live` use the real services from .env (run with VAADA_LIVE_TESTS=1)."""
from __future__ import annotations

import hashlib
import os
import re
import sys
import tempfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_TMP = tempfile.mkdtemp(prefix="vaada-test-")
os.environ.setdefault("VAADA_DB_PATH", os.path.join(_TMP, "owner.db"))
os.environ["VAADA_SECURE_COOKIES"] = "false"
os.environ["VAADA_OWNER_INGEST_ON_START"] = "false"
os.environ["VAADA_REST_PER_MINUTE"] = "100000"
if not os.environ.get("VAADA_LIVE_TESTS"):
    os.environ.setdefault("OWNER_PASSCODE", "test-passcode-123")
    os.environ.setdefault("DEMO_ATTENDEE_EMAILS", "invitee@example.org")

from app import gemini  # noqa: E402
from app.ingest.extract import Extraction, ExtractedItem  # noqa: E402


class FakeAI:
    """Deterministic stand-in for Gemini."""

    models = {"live": "gemini-4-live", "flash": "fake-flash", "lite": "fake-lite", "embed": "fake-embed"}

    def __init__(self) -> None:
        self.calls: list[str] = []

    def generate_json(self, prompt, schema, model="flash", system=None):
        self.calls.append(f"json:{schema.__name__}")
        name = schema.__name__
        if name == "Extraction":
            text = prompt.split("<<<SOURCE", 1)[-1]
            items = []
            for who, what, when in re.findall(r"\] (\w+): I'll (.+?) by (\w+day)", text):
                items.append(ExtractedItem(kind="task", title=what.strip().capitalize(), owner=who, due="2026-12-09",
                                           due_text=f"by {when}", quote=f"I'll {what} by {when}", confidence=0.9,
                                           status_hint="open"))
            for what in re.findall(r"[Ss]omeone should (.+?)\.", text):
                items.append(ExtractedItem(kind="task", title=what.capitalize(), owner=None, quote=f"someone should {what}",
                                           confidence=0.4))
            for what in re.findall(r"[Ww]e decided (.+?)\.", text):
                items.append(ExtractedItem(kind="decision", title=what.capitalize(), quote=f"we decided {what}", confidence=0.9,
                                           decided_by=["Ravi"]))
            return Extraction(items=items)
        if name == "SameWork":
            a = re.search(r"A: title='(.*?)'", prompt)
            b = re.search(r"B: title='(.*?)'", prompt)
            return schema(same=bool(a and b and a.group(1).lower() == b.group(1).lower()))
        if name == "SubQuestions":
            q = re.search(r"Question: '(.*)'", prompt)
            return schema(sub_questions=[q.group(1) if q else "question"])
        if name == "Check":
            return schema(enough=True, consistent=True)
        if name == "Draft":
            intent = re.search(r"What it must say.*?: (.*)", prompt)
            return schema(subject="Quick note", body=f"Hi,\n\n{intent.group(1) if intent else ''}\n\nThanks,\nBaharul")
        raise AssertionError(f"unexpected schema {name}")

    def generate_text(self, prompt, model="flash", system=None):
        self.calls.append("text")
        return "ok"

    def embed(self, texts, task="RETRIEVAL_DOCUMENT"):
        self.calls.append("embed")
        out = np.zeros((len(texts), 768), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 768] += 1
        n = np.linalg.norm(out, axis=1, keepdims=True)
        n[n == 0] = 1
        return out / n


class FakeIntegrations:
    def __init__(self) -> None:
        self.drafts, self.events, self.comments, self.issues, self.due_changes, self.busy_calls = [], [], [], [], [], []

    def install(self, mp):
        from app.integrations import calendar, gmail, jira

        mp.setattr(gmail, "create_draft", lambda to, subject, body: self.drafts.append((to, subject, body)) or {"draft_id": f"d{len(self.drafts)}", "message_id": "m"})
        mp.setattr(gmail, "labelled_messages", lambda max_results=20: [{
            "id": "g1", "subject": "Refund webhook", "from": "Neha <neha@phoenix.example>", "to": "me", "date": "2026-12-07T09:00:00+05:30",
            "body": "[09:00] Neha: I'll ship the refund webhook by Wednesday."}])
        mp.setattr(calendar, "busy", lambda start, end: self.busy_calls.append((start, end)) or [
            (start.replace(hour=10, minute=0), start.replace(hour=12, minute=0))])

        def create_event(summary, start, end, description, attendees):
            invite = calendar.allowed_attendees(attendees)
            self.events.append({"summary": summary, "start": start, "end": end, "invite": invite})
            return {"event_id": f"e{len(self.events)}", "html_link": "https://calendar.example/e", "invited": invite,
                    "send_updates": "all" if invite else "none"}

        mp.setattr(calendar, "create_event", create_event)
        mp.setattr(jira, "add_comment", lambda key, text: self.comments.append((key, text)) or "c1")
        mp.setattr(jira, "set_due", lambda key, due: self.due_changes.append((key, due)))
        mp.setattr(jira, "transition", lambda key, s: True)

        def create_issue(summary, description, priority, labels, due=None, issue_type="Task", assign_to_me=True):
            key = f"VD-{50 + len(self.issues)}"
            self.issues.append({"key": key, "summary": summary, "status": "To Do", "priority": priority, "owner": "Neha Sharma",
                                "assignee_email": None, "due": due, "updated_at": "2026-12-07T13:05:00+05:30",
                                "effort_hours": 4.0, "blocked_by": [], "labels": labels})
            return key

        mp.setattr(jira, "create_issue", create_issue)

        def search(jql=None, max_results=100):
            from app.ingest.pipeline import seed_issues
            from app.settings import demo_anchor

            base = [dict(i, status="Done" if i["key"] == "VD-5" else i["status"]) for i in seed_issues(demo_anchor())]
            return base + list(self.issues)

        mp.setattr(jira, "search", search)
        mp.setattr(jira, "delete_issue", lambda key: None)
        return self


@pytest.fixture
def fake_ai():
    ai = FakeAI()
    gemini.set_ai(ai)
    yield ai
    gemini.set_ai(None)


@pytest.fixture
def fakes(monkeypatch):
    from app.settings import settings

    monkeypatch.setattr(settings, "google_client_id", "x")
    monkeypatch.setattr(settings, "google_client_secret", "x")
    monkeypatch.setattr(settings, "google_refresh_token", "x")
    monkeypatch.setattr(settings, "jira_base_url", "https://jira.example")
    monkeypatch.setattr(settings, "jira_email", "x@example.org")
    monkeypatch.setattr(settings, "jira_api_token", "x")
    return FakeIntegrations().install(monkeypatch)


@pytest.fixture
def client(fake_ai, fakes):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.settings import settings
    from app.state import state

    state.__init__()
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(settings.db_path + suffix)
        except FileNotFoundError:
            pass
    with TestClient(app) as c:
        yield c
    state.__init__()


@pytest.fixture
def owner(client):
    from app.settings import settings

    r = client.post("/api/owner/login", json={"passcode": settings.owner_passcode})
    assert r.status_code == 200
    return client
