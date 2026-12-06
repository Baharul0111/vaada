"""SqliteStore: the GraphStore used in production and tests (SQLite + FTS5, numpy cosine, NetworkX view)."""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
import threading
import uuid
from pathlib import Path
from typing import Any, Iterable

import networkx as nx
import numpy as np

from ..settings import IST

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


def now_iso() -> str:
    return dt.datetime.now(IST).isoformat(timespec="seconds")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "x"


def _blob(v: np.ndarray | None) -> bytes | None:
    return None if v is None else np.asarray(v, dtype=np.float32).tobytes()


def _vec(b: bytes | None) -> np.ndarray | None:
    return None if b is None else np.frombuffer(b, dtype=np.float32)


class GraphStore:
    """Interface. SqliteStore is the only implementation (deployed and tests)."""


class SqliteStore(GraphStore):
    def __init__(self, path: str = ":memory:", scope: str = "sandbox") -> None:
        self.path = path
        self.scope = scope
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ---------------------------------------------------------------- basics
    def q(self, sql: str, args: Iterable[Any] = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(sql, tuple(args)).fetchall()

    def x(self, sql: str, args: Iterable[Any] = ()) -> int:
        with self.lock:
            cur = self.db.execute(sql, tuple(args))
            self.db.commit()
            return cur.lastrowid

    def clear(self) -> None:
        with self.lock:
            for t in ["person", "source", "task", "task_fts", "decision", "decision_fts", "jira_issue", "mention",
                      "edge", "approval", "notification", "settings", "ingested"]:
                self.db.execute(f"DELETE FROM {t}")
            self.db.commit()

    def clone_into(self, other: "SqliteStore") -> "SqliteStore":
        with self.lock:
            self.db.backup(other.db)
        return other

    def is_empty(self) -> bool:
        return not self.q("SELECT 1 FROM task LIMIT 1")

    # ---------------------------------------------------------------- settings
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        r = self.q("SELECT value FROM settings WHERE key=?", [key])
        return r[0]["value"] if r else default

    def set_setting(self, key: str, value: str) -> None:
        self.x("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", [key, value])

    # ---------------------------------------------------------------- people
    def upsert_person(self, name: str, email: str | None = None, role: str | None = None, aliases: list[str] | None = None) -> str:
        pid = "p:" + slug(name.split()[0])
        existing = self.q("SELECT * FROM person WHERE person_id=?", [pid])
        if existing:
            if email and not existing[0]["email"]:
                self.x("UPDATE person SET email=? WHERE person_id=?", [email, pid])
            return pid
        self.x("INSERT INTO person(person_id,name,email,role,aliases) VALUES(?,?,?,?,?)",
               [pid, name, email, role, json.dumps(aliases or [])])
        return pid

    def people(self) -> list[dict]:
        return [dict(r) for r in self.q("SELECT * FROM person ORDER BY name")]

    def person(self, pid: str | None) -> dict | None:
        if not pid:
            return None
        r = self.q("SELECT * FROM person WHERE person_id=?", [pid])
        return dict(r[0]) if r else None

    def find_person(self, name: str | None) -> str | None:
        """Resolve a free-text name ('Neha', 'neha sharma', 'me', an email) to a person id."""
        if not name:
            return None
        n = name.strip().lower()
        if n in ("", "none", "null", "unknown", "someone", "somebody", "team", "everyone", "unassigned"):
            return None
        for p in self.people():
            names = {p["name"].lower(), p["name"].split()[0].lower(), (p["email"] or "").lower()}
            names |= {a.lower() for a in json.loads(p["aliases"] or "[]")}
            if n in names or n.split()[0] in names:
                return p["person_id"]
        return None

    def owner_person_id(self) -> str | None:
        return self.get_setting("owner_person_id")

    # ---------------------------------------------------------------- sources
    def add_source(self, kind: str, title: str, ref: str | None, occurred_at: str | None, source_id: str | None = None) -> str:
        sid = source_id or "s:" + slug(title) + "-" + uuid.uuid4().hex[:4]
        self.x("INSERT OR REPLACE INTO source(source_id,kind,title,ref,occurred_at) VALUES(?,?,?,?,?)",
               [sid, kind, title, ref, occurred_at])
        return sid

    def source(self, sid: str) -> dict | None:
        r = self.q("SELECT * FROM source WHERE source_id=?", [sid])
        return dict(r[0]) if r else None

    def sources(self) -> list[dict]:
        return [dict(r) for r in self.q("SELECT * FROM source ORDER BY occurred_at")]

    def source_by_ref(self, ref: str) -> dict | None:
        r = self.q("SELECT * FROM source WHERE ref=?", [ref])
        return dict(r[0]) if r else None

    def mark_ingested(self, ref: str) -> None:
        self.x("INSERT OR REPLACE INTO ingested(ref, ingested_at) VALUES(?,?)", [ref, now_iso()])

    def was_ingested(self, ref: str) -> bool:
        return bool(self.q("SELECT 1 FROM ingested WHERE ref=?", [ref]))

    # ---------------------------------------------------------------- tasks
    def add_task(self, title: str, *, status: str = "open", priority: str = "P2", due: str | None = None,
                 effort_hours: float | None = None, confidence: float = 1.0, needs_check: bool = False,
                 check_reason: str | None = None, quote: str | None = None, owner_id: str | None = None,
                 requester_id: str | None = None, jira_key: str | None = None, embedding: np.ndarray | None = None,
                 created_at: str | None = None, task_id: str | None = None) -> str:
        tid = task_id or "t:" + uuid.uuid4().hex[:8]
        self.x("""INSERT INTO task(task_id,title,status,priority,due,effort_hours,confidence,needs_check,check_reason,quote,
                  owner_id,requester_id,jira_key,embedding,created_at,last_activity) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
               [tid, title, status, priority, due, effort_hours, confidence, int(needs_check), check_reason, quote,
                owner_id, requester_id, jira_key, _blob(embedding), created_at or now_iso(), created_at or now_iso()])
        self.x("INSERT INTO task_fts(task_id,title,quote) VALUES(?,?,?)", [tid, title, quote or ""])
        ts = created_at or now_iso()
        if owner_id:
            self.add_edge(owner_id, tid, "owns", valid_from=ts)
        if requester_id and requester_id != owner_id:
            self.add_edge(requester_id, tid, "requested", valid_from=ts)
        return tid

    def update_task(self, tid: str, **fields: Any) -> None:
        if not fields:
            return
        if "embedding" in fields:
            fields["embedding"] = _blob(fields["embedding"])
        if "needs_check" in fields:
            fields["needs_check"] = int(bool(fields["needs_check"]))
        cols = ",".join(f"{k}=?" for k in fields)
        self.x(f"UPDATE task SET {cols} WHERE task_id=?", [*fields.values(), tid])
        if "title" in fields or "quote" in fields:
            t = self.task(tid)
            self.x("DELETE FROM task_fts WHERE task_id=?", [tid])
            self.x("INSERT INTO task_fts(task_id,title,quote) VALUES(?,?,?)", [tid, t["title"], t["quote"] or ""])

    def set_owner(self, tid: str, owner_id: str | None, when: str | None = None) -> None:
        when = when or now_iso()
        self.x("UPDATE edge SET valid_to=? WHERE dst=? AND kind='owns' AND valid_to IS NULL", [when, tid])
        if owner_id:
            self.add_edge(owner_id, tid, "owns", valid_from=when)
        self.x("UPDATE task SET owner_id=? WHERE task_id=?", [owner_id, tid])

    def task(self, tid: str) -> dict | None:
        r = self.q("SELECT * FROM task WHERE task_id=?", [tid])
        return self._task_row(r[0]) if r else None

    def tasks(self, status: str | None = None) -> list[dict]:
        rows = self.q("SELECT * FROM task" + (" WHERE status=?" if status else ""), [status] if status else [])
        return [self._task_row(r) for r in rows]

    def _task_row(self, r: sqlite3.Row) -> dict:
        d = dict(r)
        d["embedding"] = _vec(d["embedding"])
        d["needs_check"] = bool(d["needs_check"])
        return d

    def task_by_jira(self, key: str) -> dict | None:
        r = self.q("SELECT * FROM task WHERE jira_key=?", [key])
        return self._task_row(r[0]) if r else None

    def add_mention(self, task_id: str, source_id: str, quote: str | None, owner_name: str | None, due: str | None,
                    status_hint: str | None, confidence: float | None, occurred_at: str | None) -> None:
        self.x("""INSERT INTO mention(task_id,source_id,quote,owner_name,due,status_hint,confidence,occurred_at)
                  VALUES(?,?,?,?,?,?,?,?)""", [task_id, source_id, quote, owner_name, due, status_hint, confidence, occurred_at])
        self.add_edge(task_id, source_id, "from_source", quote=quote, valid_from=occurred_at)
        t = self.task(task_id)
        if t and occurred_at and (not t["last_activity"] or occurred_at > t["last_activity"]):
            self.x("UPDATE task SET last_activity=? WHERE task_id=?", [occurred_at, task_id])

    def mentions(self, task_id: str) -> list[dict]:
        rows = self.q("""SELECT m.*, s.kind AS source_kind, s.title AS source_title, s.ref AS source_ref
                         FROM mention m JOIN source s ON s.source_id=m.source_id WHERE m.task_id=? ORDER BY m.occurred_at""",
                      [task_id])
        return [dict(r) for r in rows]

    # ---------------------------------------------------------------- decisions
    def add_decision(self, summary: str, *, topic: str | None, decided_at: str | None, quote: str | None,
                     decided_by: list[str], source_id: str | None, embedding: np.ndarray | None = None,
                     decision_id: str | None = None) -> str:
        did = decision_id or "d:" + uuid.uuid4().hex[:8]
        self.x("INSERT INTO decision(decision_id,summary,topic,decided_at,quote,embedding) VALUES(?,?,?,?,?,?)",
               [did, summary, topic, decided_at, quote, _blob(embedding)])
        self.x("INSERT INTO decision_fts(decision_id,summary,quote) VALUES(?,?,?)", [did, summary, quote or ""])
        for pid in decided_by:
            self.add_edge(pid, did, "decided", valid_from=decided_at)
        if source_id:
            self.add_edge(did, source_id, "from_source", quote=quote, valid_from=decided_at)
        return did

    def decision(self, did: str) -> dict | None:
        r = self.q("SELECT * FROM decision WHERE decision_id=?", [did])
        if not r:
            return None
        d = dict(r[0])
        d["embedding"] = _vec(d["embedding"])
        return d

    def decisions(self) -> list[dict]:
        out = []
        for r in self.q("SELECT * FROM decision ORDER BY decided_at"):
            d = dict(r)
            d["embedding"] = _vec(d["embedding"])
            out.append(d)
        return out

    def add_decision_source(self, did: str, source_id: str, quote: str | None, when: str | None) -> None:
        self.add_edge(did, source_id, "from_source", quote=quote, valid_from=when)

    def decision_people(self, did: str) -> list[str]:
        return [r["src"] for r in self.q("SELECT src FROM edge WHERE dst=? AND kind='decided' AND valid_to IS NULL", [did])]

    def decision_sources(self, did: str) -> list[dict]:
        rows = self.q("""SELECT s.*, e.quote AS quote FROM edge e JOIN source s ON s.source_id=e.dst
                         WHERE e.src=? AND e.kind='from_source' ORDER BY s.occurred_at""", [did])
        return [dict(r) for r in rows]

    # ---------------------------------------------------------------- jira
    def upsert_jira(self, key: str, summary: str, status: str, priority: str, assignee: str | None,
                    assignee_email: str | None, due: str | None, updated_at: str | None, simulated: bool = False) -> None:
        self.x("""INSERT INTO jira_issue(issue_key,summary,status,priority,assignee,assignee_email,due,updated_at,simulated)
                  VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(issue_key) DO UPDATE SET summary=excluded.summary,
                  status=excluded.status, priority=excluded.priority, assignee=excluded.assignee,
                  assignee_email=excluded.assignee_email, due=excluded.due, updated_at=excluded.updated_at,
                  simulated=excluded.simulated""",
               [key, summary, status, priority, assignee, assignee_email, due, updated_at, int(simulated)])

    def jira(self, key: str) -> dict | None:
        r = self.q("SELECT * FROM jira_issue WHERE issue_key=?", [key])
        return dict(r[0]) if r else None

    def jira_issues(self) -> list[dict]:
        return [dict(r) for r in self.q("SELECT * FROM jira_issue ORDER BY issue_key")]

    # ---------------------------------------------------------------- edges
    def add_edge(self, src: str, dst: str, kind: str, quote: str | None = None, valid_from: str | None = None) -> None:
        if self.q("SELECT 1 FROM edge WHERE src=? AND dst=? AND kind=? AND valid_to IS NULL", [src, dst, kind]):
            return
        self.x("INSERT INTO edge(src,dst,kind,quote,valid_from,valid_to,ingested_at) VALUES(?,?,?,?,?,NULL,?)",
               [src, dst, kind, quote, valid_from or now_iso(), now_iso()])

    def close_edge(self, src: str, dst: str, kind: str, when: str | None = None) -> None:
        self.x("UPDATE edge SET valid_to=? WHERE src=? AND dst=? AND kind=? AND valid_to IS NULL", [when or now_iso(), src, dst, kind])

    def edges(self, current_only: bool = True) -> list[dict]:
        return [dict(r) for r in self.q("SELECT * FROM edge" + (" WHERE valid_to IS NULL" if current_only else ""))]

    def dependencies(self, tid: str) -> list[str]:
        return [r["dst"] for r in self.q("SELECT dst FROM edge WHERE src=? AND kind='depends_on' AND valid_to IS NULL", [tid])]

    def dependents(self, tid: str) -> list[str]:
        return [r["src"] for r in self.q("SELECT src FROM edge WHERE dst=? AND kind='depends_on' AND valid_to IS NULL", [tid])]

    # ---------------------------------------------------------------- search
    def fts(self, text: str, limit: int = 8) -> list[tuple[str, str, float]]:
        words = [w for w in re.findall(r"[\w/-]+", text.lower()) if len(w) > 2 and w not in _STOP]
        if not words:
            return []
        query = " OR ".join(f'"{w}"' for w in words)
        out: list[tuple[str, str, float]] = []
        try:
            for r in self.q(f"SELECT task_id, bm25(task_fts) AS s FROM task_fts WHERE task_fts MATCH ? ORDER BY s LIMIT {limit}", [query]):
                out.append(("task", r["task_id"], -r["s"]))
            for r in self.q(f"SELECT decision_id, bm25(decision_fts) AS s FROM decision_fts WHERE decision_fts MATCH ? ORDER BY s LIMIT {limit}", [query]):
                out.append(("decision", r["decision_id"], -r["s"]))
        except sqlite3.OperationalError:
            return []
        return out

    def vectors(self) -> tuple[list[tuple[str, str]], np.ndarray | None]:
        ids, vecs = [], []
        for t in self.tasks():
            if t["embedding"] is not None:
                ids.append(("task", t["task_id"]))
                vecs.append(t["embedding"])
        for d in self.decisions():
            if d["embedding"] is not None:
                ids.append(("decision", d["decision_id"]))
                vecs.append(d["embedding"])
        return ids, (np.vstack(vecs) if vecs else None)

    # ---------------------------------------------------------------- approvals
    def add_approval(self, type_: str, title: str, payload: dict, mode: str, session_id: str | None) -> str:
        aid = "a-" + uuid.uuid4().hex[:6]
        self.x("INSERT INTO approval(approval_id,type,title,payload,status,mode,session_id,created_at) VALUES(?,?,?,?,?,?,?,?)",
               [aid, type_, title, json.dumps(payload), "pending", mode, session_id, now_iso()])
        return aid

    def approval(self, aid: str) -> dict | None:
        r = self.q("SELECT * FROM approval WHERE approval_id=?", [aid])
        return self._appr(r[0]) if r else None

    def approvals(self, status: str | None = None) -> list[dict]:
        rows = self.q("SELECT * FROM approval" + (" WHERE status=?" if status else "") + " ORDER BY created_at, rowid",
                      [status] if status else [])
        return [self._appr(r) for r in rows]

    def _appr(self, r: sqlite3.Row) -> dict:
        d = dict(r)
        d["payload"] = json.loads(d["payload"])
        d["result"] = json.loads(d["result"]) if d["result"] else None
        return d

    def update_approval(self, aid: str, status: str | None = None, payload: dict | None = None, result: dict | None = None,
                        title: str | None = None) -> None:
        if status:
            self.x("UPDATE approval SET status=? WHERE approval_id=?", [status, aid])
        if payload is not None:
            self.x("UPDATE approval SET payload=? WHERE approval_id=?", [json.dumps(payload), aid])
        if result is not None:
            self.x("UPDATE approval SET result=? WHERE approval_id=?", [json.dumps(result), aid])
        if title is not None:
            self.x("UPDATE approval SET title=? WHERE approval_id=?", [title, aid])

    # ---------------------------------------------------------------- notifications
    def notify(self, kind: str, text: str, task_id: str | None = None, dedupe_key: str | None = None,
               created_at: str | None = None) -> bool:
        try:
            self.x("INSERT INTO notification(kind,text,task_id,created_at,read,dedupe_key) VALUES(?,?,?,?,0,?)",
                   [kind, text, task_id, created_at or now_iso(), dedupe_key])
            return True
        except sqlite3.IntegrityError:
            return False

    def notifications(self) -> list[dict]:
        return [dict(r) for r in self.q("SELECT * FROM notification ORDER BY id DESC")]

    # ---------------------------------------------------------------- graph view
    def graph(self) -> nx.MultiDiGraph:
        g = nx.MultiDiGraph()
        for p in self.people():
            g.add_node(p["person_id"], type="person", label=p["name"].split()[0], name=p["name"], role=p["role"])
        for s in self.sources():
            g.add_node(s["source_id"], type="source", label=s["title"], kind=s["kind"], ref=s["ref"])
        for t in self.tasks():
            n_src = len(self.q("SELECT DISTINCT source_id FROM mention WHERE task_id=?", [t["task_id"]]))
            g.add_node(t["task_id"], type="task", label=t["title"], status=t["status"], priority=t["priority"],
                       due=t["due"], needs_check=t["needs_check"], merged=n_src > 1, n_sources=n_src)
        for d in self.decisions():
            g.add_node(d["decision_id"], type="decision", label=d["summary"])
        for j in self.jira_issues():
            g.add_node("j:" + j["issue_key"], type="jira", label=j["issue_key"], status=j["status"])
        for e in self.edges():
            if e["src"] in g and e["dst"] in g:
                g.add_edge(e["src"], e["dst"], kind=e["kind"])
        return g


_STOP = set("""the and for are was were what who whom which when where why how did does do is it its this that with about
from into our your you me my mine we they them their has have had will would should could can any all of on in to at by
be been being a an or as not no yes please tell show give list today kya hai ka ki ke ko se mein""".split())
