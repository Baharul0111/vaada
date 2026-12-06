"""Reminders: tasks due within a day (one reminder per task per day) and follow-ups for silent tasks."""
from __future__ import annotations

import datetime as dt

from . import scorer
from .settings import IST
from .store.sqlite_store import SqliteStore

SILENT_HOURS = 48


def working_hours_between(a: dt.datetime, b: dt.datetime) -> float:
    """Hours between a and b, not counting Saturdays and Sundays."""
    if b <= a:
        return 0.0
    total, t = 0.0, a
    while t < b:
        nxt = min(b, dt.datetime.combine(t.date() + dt.timedelta(days=1), dt.time(0, 0), t.tzinfo))
        if t.weekday() < 5:
            total += (nxt - t).total_seconds() / 3600
        t = nxt
    return total


def follow_up_text(first: str, title: str, owner_first: str) -> str:
    return (f"Hi {first},\n\nJust checking in on '{title}'. I haven't seen an update in a couple of days. "
            f"Is it still on track, or is anything blocking you?\n\nThanks,\n{owner_first}")


def run_pass(store: SqliteStore, now: dt.datetime, mode: str, session_id: str) -> list[str]:
    """One reminder pass. Returns the texts of new notifications."""
    new: list[str] = []
    owner_id = store.owner_person_id()
    owner = store.person(owner_id) or {"name": "Baharul"}
    for t in store.tasks():
        if t["status"] == "done":
            continue
        who = store.person(t["owner_id"])
        name = who["name"].split()[0] if who else "Someone"
        d = scorer.due_dt(t["due"])
        if d is not None:
            hours = (d - now).total_seconds() / 3600
            if 0 <= hours <= 24:
                when = f"is due {d.strftime('%a %-d %b')} (within a day)"
                text = f"Reminder: '{t['title']}' ({name}) {when}."
                if store.notify("reminder", text, t["task_id"], dedupe_key=f"rem:{t['task_id']}:{now.date()}",
                                created_at=now.isoformat()):
                    new.append(text)
        # silent: owned by a teammate, not tracked in Jira, no mention for 48 working hours
        if (who and t["owner_id"] != owner_id and not t["jira_key"] and not t["needs_check"] and t["last_activity"]):
            last = dt.datetime.fromisoformat(t["last_activity"]).astimezone(IST)
            if working_hours_between(last, now) >= SILENT_HOURS:
                text = f"Follow-up: nobody has mentioned '{t['title']}' ({name}) for 2 days. I drafted a friendly nudge."
                if store.notify("followup", text, t["task_id"], dedupe_key=f"silent:{t['task_id']}", created_at=now.isoformat()):
                    new.append(text)
                    store.add_approval("email_draft", f"Friendly follow-up to {name}: {t['title']}", {
                        "to": [who["email"]], "to_names": [who["name"]], "subject": f"Quick check-in: {t['title']}",
                        "body": follow_up_text(name, t["title"], owner["name"].split()[0]), "kind": "follow_up",
                        "task_id": t["task_id"]}, mode, session_id)
    return new
