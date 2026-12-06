"""Gmail: read the owner's 'Vaada' label; save drafts. Never sends."""
from __future__ import annotations

import base64
import email.utils
import re
from email.message import EmailMessage

from .google_auth import session

BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
LABEL = "Vaada"


def _check(r):
    if r.status_code >= 400:
        raise RuntimeError(f"Gmail API {r.status_code}: {r.text[:200]}")
    return r.json() if r.text else {}


def label_id(name: str = LABEL) -> str | None:
    for lab in _check(session().get(f"{BASE}/labels")).get("labels", []):
        if lab["name"].lower() == name.lower():
            return lab["id"]
    return None


def _body(payload: dict) -> str:
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"] + "==").decode("utf-8", "replace")
    for part in payload.get("parts", []) or []:
        t = _body(part)
        if t:
            return t
    if payload.get("mimeType") == "text/html" and payload.get("body", {}).get("data"):
        html = base64.urlsafe_b64decode(payload["body"]["data"] + "==").decode("utf-8", "replace")
        return re.sub(r"<[^>]+>", " ", html)
    return ""


def labelled_messages(max_results: int = 20) -> list[dict]:
    lid = label_id()
    if not lid:
        return []
    listing = _check(session().get(f"{BASE}/messages", params={"labelIds": lid, "maxResults": max_results}))
    out = []
    for m in listing.get("messages", []) or []:
        full = _check(session().get(f"{BASE}/messages/{m['id']}", params={"format": "full"}))
        headers = {h["name"].lower(): h["value"] for h in full["payload"].get("headers", [])}
        when = None
        if headers.get("date"):
            try:
                when = email.utils.parsedate_to_datetime(headers["date"]).isoformat()
            except Exception:  # noqa: BLE001
                when = None
        out.append({
            "id": m["id"], "subject": headers.get("subject", "(no subject)"), "from": headers.get("from", ""),
            "to": headers.get("to", ""), "date": when, "body": _body(full["payload"])[:8000],
        })
    return out


def create_draft(to: list[str] | str, subject: str, body: str) -> dict:
    msg = EmailMessage()
    msg["To"] = ", ".join(to) if isinstance(to, list) else to
    msg["Subject"] = subject
    msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    d = _check(session().post(f"{BASE}/drafts", json={"message": {"raw": raw}}))
    return {"draft_id": d["id"], "message_id": d["message"]["id"]}


def get_draft(draft_id: str) -> dict:
    return _check(session().get(f"{BASE}/drafts/{draft_id}", params={"format": "metadata"}))


def delete_draft(draft_id: str) -> None:
    r = session().delete(f"{BASE}/drafts/{draft_id}")
    if r.status_code >= 400 and r.status_code != 404:
        raise RuntimeError(f"Gmail API {r.status_code}")
