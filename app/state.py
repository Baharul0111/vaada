"""Stores per visitor (sandbox, isolated in-memory copy of the demo) and one owner store (real mode)."""
from __future__ import annotations

import datetime as dt
import json
import logging
import threading
import time
from collections import OrderedDict

from .gemini import get_ai
from .ingest import pipeline
from .reminders import run_pass
from .settings import DATA, IST, default_demo_now, demo_anchor, settings
from .store.sqlite_store import SqliteStore
from .tools import core
from .tools.context import ToolContext, reset_ctx, set_ctx

log = logging.getLogger("vaada.state")
MAX_SANDBOXES = 60
SANDBOX_IDLE_SECONDS = 3 * 3600


class with_ctx:
    def __init__(self, store: SqliteStore, mode: str, session_id: str, user_said: str = "", **extras) -> None:
        self.c = ToolContext(store=store, mode=mode, session_id=session_id, user_said=user_said, extras=extras)

    def __enter__(self) -> ToolContext:
        self.tok = set_ctx(self.c)
        return self.c

    def __exit__(self, *a) -> None:
        reset_ctx(self.tok)


def prepare(store: SqliteStore, mode: str, session_id: str, extracted: dict | None = None) -> None:
    """Fresh demo state: Team Phoenix loaded (pre-extracted, zero Gemini calls), clock at Monday 1 PM."""
    store.clear()
    anchor = demo_anchor()
    store.set_setting("anchor", anchor.isoformat())
    store.set_setting("DEMO_NOW", default_demo_now(anchor).isoformat())
    store.set_setting("mode", mode)
    res = pipeline.load_demo(store, anchor, extracted)
    with with_ctx(store, mode, session_id) as c:
        for mr in res["meeting_requests"]:
            try:
                core.propose_meeting(mr["title"], mr.get("attendees") or [], mr.get("due_text") or mr.get("due") or "Thursday")
            except Exception as e:  # noqa: BLE001
                log.warning("meeting proposal failed: %s", e)
        run_pass(store, c.now(), mode, session_id)


class AppState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.extracted: dict | None = None
        self.base: SqliteStore | None = None
        self.sandboxes: OrderedDict[str, tuple[SqliteStore, float]] = OrderedDict()
        self.owner: SqliteStore | None = None
        self.owner_ready = False
        self.owner_status = "not started"
        self.ready = False
        self.chat = None
        self.p0_seen: set[str] = set()

    # ------------------------------------------------------------ startup
    def start(self) -> None:
        t0 = time.time()
        self.extracted = json.loads((DATA / "extracted.json").read_text())
        base = SqliteStore(":memory:", scope="base")
        prepare(base, "sandbox", "base", self.extracted)
        self.base = base
        self.ready = True
        log.info("Demo team loaded in %.2fs", time.time() - t0)
        if settings.owner_configured and settings.owner_ingest_on_start:
            threading.Thread(target=self.build_owner, daemon=True).start()

    # ------------------------------------------------------------ sandbox
    def sandbox(self, sid: str) -> SqliteStore:
        with self.lock:
            now = time.time()
            for k in [k for k, (_, ts) in self.sandboxes.items() if now - ts > SANDBOX_IDLE_SECONDS]:
                self.sandboxes.pop(k, None)
            if sid in self.sandboxes:
                st, _ = self.sandboxes.pop(sid)
            else:
                st = self.base.clone_into(SqliteStore(":memory:", scope=sid))
            self.sandboxes[sid] = (st, now)
            while len(self.sandboxes) > MAX_SANDBOXES:
                self.sandboxes.popitem(last=False)
            return st

    def reset_sandbox(self, sid: str) -> SqliteStore:
        with self.lock:
            self.sandboxes.pop(sid, None)
        return self.sandbox(sid)

    # ------------------------------------------------------------ owner
    def owner_store(self) -> SqliteStore:
        with self.lock:
            if self.owner is None:
                self.owner = SqliteStore(settings.db_path, scope="owner")
                if self.owner.is_empty():
                    prepare(self.owner, "owner", "owner", self.extracted)
            return self.owner

    def build_owner(self, reset_jira: bool = False) -> None:
        try:
            self.owner_status = "loading"
            st = SqliteStore(settings.db_path, scope="owner")
            with self.lock:
                self.owner = st
            if reset_jira and settings.jira_configured:
                self.reset_jira_demo()
            prepare(st, "owner", "owner", self.extracted)
            self.sync_owner(st)
            self.owner_ready = True
            self.owner_status = "ready"
        except Exception as e:  # noqa: BLE001
            log.exception("owner build failed")
            self.owner_status = f"error: {type(e).__name__}"

    def sync_owner(self, st: SqliteStore | None = None) -> dict:
        """Read the owner's real Jira project and 'Vaada' Gmail label; notice new P0s and re-plan."""
        st = st or self.owner_store()
        out = {"jira": 0, "gmail": 0, "p0": []}
        ai = get_ai()
        if settings.jira_configured:
            from .integrations import jira

            issues = jira.search()
            pipeline.ingest_jira_live(st, ai, issues)
            out["jira"] = len(issues)
            for i in issues:
                if i["priority"] == "Highest" and (i["status"] or "").lower() != "done":
                    key = f"{i['key']}"
                    if st.get_setting(f"replanned:{key}") is None:
                        with with_ctx(st, "owner", "owner"):
                            core.replan_for_p0(key)
                        st.set_setting(f"replanned:{key}", "1")
                        out["p0"].append(key)
        if settings.google_configured:
            from .integrations import gmail

            for m in gmail.labelled_messages():
                ref = f"gmail:{m['id']}"
                if st.was_ingested(ref):
                    continue
                text = f"From: {m['from']}\nTo: {m['to']}\nSubject: {m['subject']}\n\n{m['body']}"
                pipeline.ingest_text(st, ai, "email", f"Email: {m['subject']}", text, m["date"], ref=ref)
                out["gmail"] += 1
        st.set_setting("last_sync", dt.datetime.now(IST).isoformat(timespec="seconds"))
        return out

    def reset_jira_demo(self) -> dict:
        """Owner reset: delete Vaada-created P0 issues and put the seed issues back on this demo week."""
        from .integrations import jira

        seed = json.loads((DATA / "jira_seed.json").read_text())
        anchor = demo_anchor()
        removed = []
        for i in jira.search(f"project = {settings.jira_project_key} AND labels = vaada-p0"):
            jira.delete_issue(i["key"])
            removed.append(i["key"])
        by_summary = {i["summary"]: i for i in jira.search()}
        for s in seed["issues"]:
            cur = by_summary.get(s["summary"])
            if not cur:
                continue
            due = (anchor + dt.timedelta(days=s["due_offset"])).isoformat()
            if cur["due"] != due:
                jira.set_due(cur["key"], due)
            if (cur["status"] or "") != s["status"]:
                jira.transition(cur["key"], s["status"])
        return {"removed": removed}


state = AppState()
