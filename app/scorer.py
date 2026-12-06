"""Deterministic scorer and re-planner (architecture.md section 5)."""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

from .settings import IST
from .store.sqlite_store import SqliteStore

PRIORITY_WEIGHT = {"P0": 100, "P1": 60, "P2": 30, "P3": 10}
CAPACITY = 6.0  # focused hours per working day
DAY_START, DAY_END = 10, 18


def due_dt(due: str | None) -> dt.datetime | None:
    if not due:
        return None
    d = dt.date.fromisoformat(due[:10])
    return dt.datetime.combine(d, dt.time(DAY_END, 0), IST)


def effort(t: dict) -> float:
    if t.get("effort_hours"):
        return float(t["effort_hours"])
    return 4.0 if t["priority"] == "P0" else 2.0


def open_dependencies(store: SqliteStore, tid: str) -> list[dict]:
    out = []
    for d in store.dependencies(tid):
        t = store.task(d)
        if t and t["status"] != "done":
            out.append(t)
    return out


def is_blocked(store: SqliteStore, t: dict) -> bool:
    return t["status"] == "blocked" or bool(open_dependencies(store, t["task_id"]))


def score(store: SqliteStore, t: dict, now: dt.datetime) -> float:
    s = PRIORITY_WEIGHT.get(t["priority"], 30)
    d = due_dt(t["due"])
    if d is not None:
        hours = (d - now).total_seconds() / 3600
        if hours < 0:
            s += 50
        elif hours <= 24:
            s += 40
        elif hours <= 72:
            s += 20
    dependents = [x for x in store.dependents(t["task_id"]) if (store.task(x) or {}).get("status") != "done"]
    s += 15 * len(dependents)
    return s


def ranked(store: SqliteStore, now: dt.datetime, person_id: str | None = None) -> list[dict]:
    out = []
    for t in store.tasks():
        if t["status"] == "done":
            continue
        if person_id and t["owner_id"] != person_id:
            continue
        out.append({**t, "score": score(store, t, now)})
    out.sort(key=lambda t: (-t["score"], t["due"] or "9999"))
    return out


# ---------------------------------------------------------------- simulation
def workdays_from(now: dt.datetime, n: int = 30) -> list[dt.date]:
    days, d = [], now.astimezone(IST).date()
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += dt.timedelta(days=1)
    return days


def start_offset(now: dt.datetime) -> float:
    """Working hours already gone on the first working day (scaled to capacity)."""
    n = now.astimezone(IST)
    if n.weekday() >= 5:
        return 0.0
    elapsed = (n.hour + n.minute / 60) - DAY_START
    return max(0.0, min(CAPACITY, elapsed * CAPACITY / (DAY_END - DAY_START)))


@dataclass
class Slot:
    task_id: str
    finish_h: float
    finish_date: dt.date


def simulate(store: SqliteStore, now: dt.datetime, first: str | None = None) -> dict[str, Slot]:
    """Schedule all open owned tasks: `first` (the P0) first, then earliest-deadline-first, respecting dependencies
    and 6 h/day capacity per person. Returns finish time per task."""
    days = workdays_from(now)
    tasks = {t["task_id"]: t for t in store.tasks() if t["status"] != "done" and t["owner_id"]}
    order = sorted(tasks.values(), key=lambda t: (0 if t["task_id"] == first else 1,
                                                  0 if t["priority"] == "P0" else 1, t["due"] or "9999", t["task_id"]))
    cursor: dict[str, float] = {}
    base = start_offset(now)
    done: dict[str, Slot] = {}

    def place(t: dict, stack: tuple = ()) -> float:
        if t["task_id"] in done:
            return done[t["task_id"]].finish_h
        ready = base
        for dep in store.dependencies(t["task_id"]):
            if dep in tasks and dep not in stack:
                ready = max(ready, place(tasks[dep], stack + (t["task_id"],)))
        start = max(cursor.get(t["owner_id"], base), ready)
        finish = start + effort(t)
        cursor[t["owner_id"]] = finish
        idx = max(0, math.ceil(finish / CAPACITY - 1e-9) - 1)
        done[t["task_id"]] = Slot(t["task_id"], finish, days[min(idx, len(days) - 1)])
        return finish

    for t in order:
        place(t)
    return done


def replan(store: SqliteStore, now: dt.datetime, p0_task_id: str, horizon_days: int = 3) -> dict:
    """Compare the plan without and with the P0. Slipped = finishes after its due date with the P0 but not before."""
    days = workdays_from(now)
    horizon_end = days[horizon_days - 1] if len(days) >= horizon_days else days[-1]
    p0 = store.task(p0_task_id)
    store.update_task(p0_task_id, status="done")  # baseline without the P0
    try:
        before = simulate(store, now)
    finally:
        store.update_task(p0_task_id, status=p0["status"] if p0["status"] != "done" else "open")
    after = simulate(store, now, first=p0_task_id)
    slipped, affected = [], {}
    for tid, slot in after.items():
        if tid == p0_task_id:
            continue
        t = store.task(tid)
        if not t["due"]:
            continue
        due = dt.date.fromisoformat(t["due"][:10])
        was = before.get(tid)
        if slot.finish_date > due and (was is None or was.finish_date <= due or slot.finish_date > was.finish_date):
            if dt.date.fromisoformat(t["due"][:10]) <= horizon_end + dt.timedelta(days=7):
                owner = store.person(t["owner_id"])
                slipped.append({"task_id": tid, "title": t["title"], "owner": owner["name"] if owner else None,
                                "owner_id": t["owner_id"], "old_due": t["due"][:10], "new_due": slot.finish_date.isoformat(),
                                "jira_key": t["jira_key"]})
    for s in slipped:
        affected[s["owner_id"]] = {"why": f"'{s['title']}' moves to {s['new_due']}"}
        for dep in store.dependents(s["task_id"]):
            t = store.task(dep)
            if t and t["status"] != "done" and t["owner_id"] and t["owner_id"] not in affected:
                affected[t["owner_id"]] = {"why": f"'{t['title']}' waits for '{s['title']}'"}
        req = store.q("SELECT src FROM edge WHERE dst=? AND kind='requested' AND valid_to IS NULL", [s["task_id"]])
        for r in req:
            affected.setdefault(r["src"], {"why": f"asked for '{s['title']}'"})
    p0_slot = after.get(p0_task_id)
    return {
        "p0": {"task_id": p0_task_id, "title": p0["title"], "jira_key": p0["jira_key"],
               "finish": p0_slot.finish_date.isoformat() if p0_slot else None},
        "slipped": slipped,
        "affected": [{"person_id": pid, "name": (store.person(pid) or {}).get("name"), **v} for pid, v in affected.items()],
    }
