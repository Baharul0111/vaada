"""Google Calendar: free/busy on the owner's calendar and event creation after approval."""
from __future__ import annotations

import datetime as dt

from ..settings import IST, settings
from .google_auth import session

BASE = "https://www.googleapis.com/calendar/v3"


def _check(r):
    if r.status_code >= 400:
        raise RuntimeError(f"Calendar API {r.status_code}: {r.text[:200]}")
    return r.json() if r.text else {}


def busy(start: dt.datetime, end: dt.datetime) -> list[tuple[dt.datetime, dt.datetime]]:
    body = {"timeMin": start.isoformat(), "timeMax": end.isoformat(), "timeZone": "Asia/Kolkata", "items": [{"id": "primary"}]}
    d = _check(session().post(f"{BASE}/freeBusy", json=body))
    out = []
    for b in d.get("calendars", {}).get("primary", {}).get("busy", []):
        out.append((dt.datetime.fromisoformat(b["start"].replace("Z", "+00:00")).astimezone(IST),
                    dt.datetime.fromisoformat(b["end"].replace("Z", "+00:00")).astimezone(IST)))
    return out


def allowed_attendees(emails: list[str]) -> list[str]:
    allow = set(settings.demo_attendee_emails)
    return [e for e in emails if e and e.lower() in allow]


def create_event(summary: str, start: dt.datetime, end: dt.datetime, description: str, attendees: list[str]) -> dict:
    invite = allowed_attendees(attendees)
    body = {
        "summary": summary,
        "description": description,
        "start": {"dateTime": start.isoformat(), "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": end.isoformat(), "timeZone": "Asia/Kolkata"},
        "attendees": [{"email": e} for e in invite],
        "reminders": {"useDefault": True},
    }
    send = "all" if invite else "none"
    d = _check(session().post(f"{BASE}/calendars/primary/events", params={"sendUpdates": send}, json=body))
    return {"event_id": d["id"], "html_link": d.get("htmlLink"), "invited": invite, "send_updates": send}


def get_event(event_id: str) -> dict:
    return _check(session().get(f"{BASE}/calendars/primary/events/{event_id}"))


def delete_event(event_id: str) -> None:
    r = session().delete(f"{BASE}/calendars/primary/events/{event_id}", params={"sendUpdates": "none"})
    if r.status_code >= 400 and r.status_code not in (404, 410):
        raise RuntimeError(f"Calendar API {r.status_code}")
