"""Jira Cloud (free site): read the demo project, create the P0, comment, change due dates."""
from __future__ import annotations

import datetime as dt
import re

import requests

from ..settings import IST, settings

OWNER_LABEL = re.compile(r"^owner-([a-z]+)$")
EFFORT_LABEL = re.compile(r"^effort-(\d+(?:\.\d+)?)h$")
FIRST_NAMES = {"baharul": "Baharul Islam", "neha": "Neha Sharma", "ravi": "Ravi Kumar", "amit": "Amit Verma", "priya": "Priya Nair"}


def _auth():
    return (settings.jira_email, settings.jira_api_token)


def _url(path: str) -> str:
    return f"{settings.jira_base_url}/rest/api/3{path}"


def _check(r: requests.Response):
    if r.status_code >= 400:
        raise RuntimeError(f"Jira API {r.status_code}: {r.text[:300]}")
    return r.json() if r.text else {}


def adf(text: str) -> dict:
    return {"type": "doc", "version": 1, "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]}


def adf_text(node) -> str:
    if not node:
        return ""
    if isinstance(node, str):
        return node
    if node.get("type") == "text":
        return node.get("text", "")
    return " ".join(adf_text(c) for c in node.get("content", []) or [])


def _iso(ts: str | None) -> str | None:
    if not ts:
        return None
    ts = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", ts)
    return dt.datetime.fromisoformat(ts).astimezone(IST).isoformat(timespec="seconds")


def to_issue(raw: dict) -> dict:
    f = raw["fields"]
    labels = f.get("labels") or []
    owner = None
    effort = None
    for lab in labels:
        m = OWNER_LABEL.match(lab)
        if m:
            owner = FIRST_NAMES.get(m.group(1), m.group(1).title())
        m = EFFORT_LABEL.match(lab)
        if m:
            effort = float(m.group(1))
    if not owner and f.get("assignee"):
        owner = f["assignee"].get("displayName")
    blocked_by = []
    for link in f.get("issuelinks") or []:
        if link.get("type", {}).get("name") == "Blocks" and link.get("inwardIssue"):
            blocked_by.append(link["inwardIssue"]["key"])
    desc = adf_text(f.get("description"))
    blocked_by += [k for k in re.findall(r"Blocked by ([A-Z][A-Z0-9]+-\d+)", desc) if k not in blocked_by]
    return {
        "key": raw["key"], "summary": f.get("summary") or "", "status": (f.get("status") or {}).get("name"),
        "priority": (f.get("priority") or {}).get("name"), "owner": owner,
        "assignee_email": (f.get("assignee") or {}).get("emailAddress"), "due": f.get("duedate"),
        "updated_at": _iso(f.get("updated")), "effort_hours": effort, "blocked_by": blocked_by, "labels": labels,
        "description": desc[:2000],
    }


FIELDS = ["summary", "status", "priority", "duedate", "assignee", "labels", "updated", "description", "issuelinks"]


def search(jql: str | None = None, max_results: int = 100) -> list[dict]:
    jql = jql or f"project = {settings.jira_project_key} ORDER BY created ASC"
    out, token = [], None
    while True:
        body = {"jql": jql, "fields": FIELDS, "maxResults": min(max_results, 100)}
        if token:
            body["nextPageToken"] = token
        d = _check(requests.post(_url("/search/jql"), auth=_auth(), json=body, timeout=20))
        out += [to_issue(i) for i in d.get("issues", [])]
        token = d.get("nextPageToken")
        if not token or len(out) >= max_results:
            return out


def get_issue(key: str) -> dict:
    return to_issue(_check(requests.get(_url(f"/issue/{key}"), auth=_auth(), params={"fields": ",".join(FIELDS)}, timeout=20)))


def myself() -> dict:
    return _check(requests.get(_url("/myself"), auth=_auth(), timeout=20))


def create_issue(summary: str, description: str, priority: str, labels: list[str], due: str | None = None,
                 issue_type: str = "Task", assign_to_me: bool = True) -> str:
    fields = {
        "project": {"key": settings.jira_project_key}, "summary": summary, "description": adf(description),
        "issuetype": {"name": issue_type}, "priority": {"name": priority}, "labels": labels,
    }
    if due:
        fields["duedate"] = due
    if assign_to_me:
        fields["assignee"] = {"accountId": myself()["accountId"]}
    return _check(requests.post(_url("/issue"), auth=_auth(), json={"fields": fields}, timeout=20))["key"]


def add_comment(key: str, text: str) -> str:
    return _check(requests.post(_url(f"/issue/{key}/comment"), auth=_auth(), json={"body": adf(text)}, timeout=20))["id"]


def set_due(key: str, due: str) -> None:
    _check(requests.put(_url(f"/issue/{key}"), auth=_auth(), json={"fields": {"duedate": due}}, timeout=20))


def transition(key: str, to_status: str) -> bool:
    d = _check(requests.get(_url(f"/issue/{key}/transitions"), auth=_auth(), timeout=20))
    for t in d.get("transitions", []):
        if t["to"]["name"].lower() == to_status.lower() or t["name"].lower() == to_status.lower():
            _check(requests.post(_url(f"/issue/{key}/transitions"), auth=_auth(), json={"transition": {"id": t["id"]}}, timeout=20))
            return True
    return False


def link_blocks(blocker: str, blocked: str) -> None:
    body = {"type": {"name": "Blocks"}, "outwardIssue": {"key": blocked}, "inwardIssue": {"key": blocker}}
    _check(requests.post(_url("/issueLink"), auth=_auth(), json=body, timeout=20))


def delete_issue(key: str) -> None:
    r = requests.delete(_url(f"/issue/{key}"), auth=_auth(), timeout=20)
    if r.status_code >= 400 and r.status_code != 404:
        raise RuntimeError(f"Jira API {r.status_code}: {r.text[:200]}")
