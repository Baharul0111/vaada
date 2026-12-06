"""Vaada FastAPI service: web app, REST API, tools endpoint for the Live voice session, typed chat (ADK)."""
from __future__ import annotations

import asyncio
import datetime as dt
import hmac
import logging
import secrets
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, SignatureExpired, TimestampSigner
from pydantic import BaseModel

from . import limits, scorer
from .gemini import QuotaBusy, get_ai
from .reminders import run_pass
from .settings import IST, WEB, default_demo_now, settings, thursday_9am
from .state import state, with_ctx
from .tools import core

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("vaada")
signer = TimestampSigner(settings.session_secret, salt="vaada-owner")
OWNER_COOKIE, SID_COOKIE = "vaada_owner", "vaada_sid"
OWNER_MAX_AGE = 12 * 3600
BUSY = {"error": QuotaBusy.message, "busy": True}


async def reminder_loop() -> None:
    while True:
        await asyncio.sleep(settings.reminder_interval_seconds)
        try:
            await run_in_threadpool(reminder_tick)
        except Exception:  # noqa: BLE001
            log.exception("reminder tick failed")


def reminder_tick() -> None:
    if state.owner_ready and state.owner is not None:
        try:
            state.sync_owner(state.owner)
        except Exception as e:  # noqa: BLE001
            log.warning("owner sync failed: %s", type(e).__name__)
        with with_ctx(state.owner, "owner", "owner") as c:
            run_pass(state.owner, c.now(), "owner", "owner")
    for sid, (st, ts) in list(state.sandboxes.items()):
        if time.time() - ts < 1800:
            with with_ctx(st, "sandbox", sid) as c:
                run_pass(st, c.now(), "sandbox", sid)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(state.start)
    task = asyncio.create_task(reminder_loop())
    yield
    task.cancel()


app = FastAPI(title="Vaada", lifespan=lifespan)


# ---------------------------------------------------------------- middleware: rate limit + session cookie
def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and not limits.rest.allow(client_ip(request)):
        return JSONResponse({"error": "Too many requests. Please slow down for a minute."}, status_code=429)
    sid = request.cookies.get(SID_COOKIE)
    new_sid = None
    if not sid or len(sid) > 64:
        sid = new_sid = secrets.token_urlsafe(16)
    request.state.sid = sid
    response = await call_next(request)
    if new_sid:
        response.set_cookie(SID_COOKIE, new_sid, httponly=True, samesite="strict", secure=settings.secure_cookies,
                            max_age=7 * 24 * 3600)
    return response


def is_owner(request: Request) -> bool:
    if not settings.owner_configured:
        return False
    tok = request.cookies.get(OWNER_COOKIE)
    if not tok:
        return False
    try:
        signer.unsign(tok, max_age=OWNER_MAX_AGE)
        return True
    except (BadSignature, SignatureExpired):
        return False


def ctx_for(request: Request, user_said: str = "", **extras):
    if is_owner(request):
        return with_ctx(state.owner_store(), "owner", "owner", user_said, **extras)
    return with_ctx(state.sandbox(request.state.sid), "sandbox", request.state.sid, user_said, **extras)


def call(request: Request, fn, *args, user_said: str = "", **extras) -> Any:
    with ctx_for(request, user_said, **extras):
        return fn(*args)


async def threaded(request: Request, fn, *args, user_said: str = "", **extras):
    try:
        return await run_in_threadpool(call, request, fn, *args, user_said=user_said, **extras)
    except QuotaBusy:
        return JSONResponse(BUSY, status_code=429)


# ---------------------------------------------------------------- pages
@app.get("/")
async def index():
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
async def sw():
    return FileResponse(WEB / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/healthz")
async def healthz():
    return {"ok": True, "ready": state.ready}


# ---------------------------------------------------------------- state / about
def _state(request: Request) -> dict:
    from .tools.context import ctx

    c = ctx()
    models = {}
    try:
        models = get_ai().models if settings.gemini_api_key else {}
    except Exception:  # noqa: BLE001
        models = {}
    return {
        "ready": state.ready, "mode": c.mode, "owner_configured": settings.owner_configured,
        "owner_status": state.owner_status if c.owner else None,
        "now": c.now().isoformat(), "now_label": c.now().strftime("%A %-d %b, %-I:%M %p IST"),
        "anchor": c.anchor().isoformat(), "voice": limits.voice.status(), "models": models,
        "counts": {"tasks": len(c.store.tasks()), "decisions": len(c.store.decisions()), "sources": len(c.store.sources()),
                   "pending": len(c.store.approvals("pending"))},
        "last_sync": c.store.get_setting("last_sync"),
    }


@app.get("/api/state")
async def api_state(request: Request):
    return await threaded(request, _state, request)


# ---------------------------------------------------------------- owner login
class Passcode(BaseModel):
    passcode: str


@app.post("/api/owner/login")
async def owner_login(body: Passcode, request: Request):
    if not settings.owner_configured or not hmac.compare_digest(body.passcode.strip().encode(), settings.owner_passcode.encode()):
        await asyncio.sleep(1.0)
        return JSONResponse({"error": "Wrong passcode."}, status_code=401)
    resp = JSONResponse({"ok": True, "mode": "owner"})
    resp.set_cookie(OWNER_COOKIE, signer.sign(b"owner").decode(), httponly=True, secure=settings.secure_cookies,
                    samesite="strict", max_age=OWNER_MAX_AGE)
    return resp


@app.post("/api/owner/logout")
async def owner_logout():
    resp = JSONResponse({"ok": True, "mode": "sandbox"})
    resp.delete_cookie(OWNER_COOKIE)
    return resp


# ---------------------------------------------------------------- plan / graph / notifications / approvals
def _plan() -> dict:
    from .tools.context import ctx

    c = ctx()
    now = c.now()
    team = [core.task_view(c.store, t, now) for t in scorer.ranked(c.store, now)]
    me = c.store.owner_person_id()
    return {"now": now.isoformat(), "now_label": now.strftime("%A %-d %b, %-I:%M %p IST"), "tasks": team,
            "mine": [t for t in team if t["owner"] and c.store.find_person(t["owner"]) == me],
            "done": [core.task_view(c.store, t, now) for t in c.store.tasks("done")],
            "decisions": [core._decision_view(c.store, d["decision_id"]) for d in c.store.decisions()]}


@app.get("/api/plan")
async def api_plan(request: Request):
    return await threaded(request, _plan)


def _graph() -> dict:
    from .tools.context import ctx

    g = ctx().store.graph()
    nodes = [{"data": {"id": n, **{k: v for k, v in d.items() if v is not None}}} for n, d in g.nodes(data=True)]
    edges = [{"data": {"id": f"e{i}", "source": u, "target": v, "kind": d.get("kind")}}
             for i, (u, v, d) in enumerate(g.edges(data=True))]
    return {"nodes": nodes, "edges": edges}


@app.get("/api/graph")
async def api_graph(request: Request):
    return await threaded(request, _graph)


def _notifications() -> dict:
    from .tools.context import ctx

    c = ctx()
    run_pass(c.store, c.now(), c.mode, c.session_id)  # a reminder pass on every page load
    return {"notifications": c.store.notifications()[:40]}


@app.get("/api/notifications")
async def api_notifications(request: Request):
    return await threaded(request, _notifications)


def _approvals() -> dict:
    from .tools.context import ctx

    rows = ctx().store.approvals()
    order = {"pending": 0, "approved": 1, "failed": 2, "done": 3, "simulated": 3, "skipped": 4}
    rows.sort(key=lambda a: (order.get(a["status"], 5), a["created_at"]), reverse=False)
    return {"approvals": rows}


@app.get("/api/approvals")
async def api_approvals(request: Request):
    return await threaded(request, _approvals)


def _approve(aid: str) -> dict:
    from .tools.context import ctx

    a = ctx().store.approval(aid)
    if not a:
        return {"ok": False, "error": "No such approval."}
    return core.execute(a)


@app.post("/api/approvals/{aid}/approve")
async def api_approve(aid: str, request: Request):
    return await threaded(request, _approve, aid, ui_approved=True)


@app.post("/api/approvals/{aid}/skip")
async def api_skip(aid: str, request: Request):
    return await threaded(request, core.skip_action, aid)


EDITABLE = {"to", "subject", "body", "start", "end", "summary", "new_due", "text", "invite"}


def _edit(aid: str, changes: dict) -> dict:
    from .tools.context import ctx

    store = ctx().store
    a = store.approval(aid)
    if not a or a["status"] != "pending":
        return {"ok": False, "error": "Only pending approvals can be edited."}
    p = dict(a["payload"])
    for k, v in changes.items():
        if k not in EDITABLE:
            continue
        if k == "invite":
            v = [e for e in (v if isinstance(v, list) else str(v).split(",")) if e.strip().lower() in settings.demo_attendee_emails]
        if k == "to" and isinstance(v, str):
            v = [x.strip() for x in v.split(",") if x.strip()]
        if k in ("start",) and "end" not in changes and p.get("end"):
            dur = dt.datetime.fromisoformat(p["end"]) - dt.datetime.fromisoformat(p["start"])
            p["end"] = (dt.datetime.fromisoformat(v) + dur).isoformat()
        p[k] = v
    store.update_approval(aid, payload=p)
    return {"ok": True, "approval": store.approval(aid)}


@app.patch("/api/approvals/{aid}")
async def api_edit(aid: str, request: Request):
    body = await request.json()
    return await threaded(request, _edit, aid, body if isinstance(body, dict) else {})


# ---------------------------------------------------------------- tools (Live voice session)
class ToolCall(BaseModel):
    args: dict = {}
    user_said: str = ""


@app.post("/api/tools/{name}")
async def api_tool(name: str, body: ToolCall, request: Request):
    fn = core.TOOLS.get(name)
    if fn is None:
        return JSONResponse({"error": f"Unknown tool {name}"}, status_code=404)
    args = {k: v for k, v in (body.args or {}).items() if isinstance(k, str)}

    def run():
        try:
            return fn(**args)
        except TypeError as e:
            return {"error": f"Bad arguments: {e}"}

    res = await threaded(request, run, user_said=body.user_said[:500])
    return res


# ---------------------------------------------------------------- typed chat (ADK agent)
class ChatIn(BaseModel):
    message: str


@app.post("/api/chat")
async def api_chat(body: ChatIn, request: Request):
    text = body.message.strip()[:2000]
    if not text:
        return JSONResponse({"error": "Type a question."}, status_code=400)
    if not limits.chat_daily.take():
        return JSONResponse({"error": "Today's free chat allowance is used up. Please try again tomorrow."}, status_code=429)
    if state.chat is None:
        from .agent import ChatAgent

        state.chat = ChatAgent(get_ai().model_for("flash"), get_ai())
    owner = is_owner(request)
    key = "owner" if owner else request.state.sid
    with ctx_for(request, text):
        try:
            res = await state.chat.ask(key, text)
        except QuotaBusy:
            return JSONResponse(BUSY, status_code=429)
        except Exception as e:  # noqa: BLE001
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                return JSONResponse(BUSY, status_code=429)
            log.exception("chat failed")
            return JSONResponse({"error": "Sorry, something went wrong answering that. Please try again."}, status_code=500)
    return res


# ---------------------------------------------------------------- voice token
@app.get("/api/live-token")
async def live_token(request: Request):
    vsid, err = limits.voice.start()
    if err:
        return JSONResponse({"error": err}, status_code=429 if "allowance" in err or "running" in err else 503)
    try:
        from .live_token import mint

        tok = await run_in_threadpool(mint, get_ai())
    except Exception as e:  # noqa: BLE001
        limits.voice.end(vsid)
        busy = "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e)
        log.warning("live token failed: %s", type(e).__name__)
        return JSONResponse({"error": QuotaBusy.message if busy else
                             "Voice is unavailable on the free tier right now. Please type instead."}, status_code=503)
    return {**tok, "voice_session_id": vsid, "max_seconds": settings.voice_session_seconds}


class LiveEnd(BaseModel):
    voice_session_id: str
    model_failed: str | None = None


@app.post("/api/live-end")
async def live_end(body: LiveEnd):
    limits.voice.end(body.voice_session_id)
    if body.model_failed:
        from .live_token import mark_model_failed

        mark_model_failed(body.model_failed)
    return {"ok": True}


# ---------------------------------------------------------------- ingest (paste box)
class PasteIn(BaseModel):
    kind: str = "meeting"
    title: str = ""
    text: str


def _paste(kind: str, title: str, text: str) -> dict:
    from .ingest import pipeline
    from .tools.context import ctx

    c = ctx()
    kind = kind if kind in ("meeting", "chat") else "meeting"
    title = (title.strip() or f"Pasted {kind}")[:80]
    res = pipeline.ingest_text(c.store, get_ai(), kind, title, text, c.now().isoformat(), ref=None)
    c.store.x("UPDATE source SET kind='paste' WHERE source_id=?", [res["source_id"]])
    for mr in res["meeting_requests"]:
        core.propose_meeting(mr["title"], mr.get("attendees") or [], mr.get("due_text") or mr.get("due") or "tomorrow")
    return {"ok": True, "found": [{"kind": i["kind"], "title": i["title"], "owner": i["owner"], "due": i["due"],
                                   "confidence": i["confidence"]} for i in res["items"]],
            "tasks": len(res["tasks"]), "decisions": len(res["decisions"])}


@app.post("/api/ingest/paste")
async def api_paste(body: PasteIn, request: Request):
    if len(body.text) > settings.max_paste_chars:
        return JSONResponse({"error": f"Please paste at most {settings.max_paste_chars:,} characters."}, status_code=413)
    if len(body.text.strip()) < 20:
        return JSONResponse({"error": "Paste a meeting transcript or chat thread first."}, status_code=400)
    return await threaded(request, _paste, body.kind, body.title, body.text)


# ---------------------------------------------------------------- demo controls
@app.post("/api/demo/load")
async def demo_load(request: Request):
    return await demo_reset(request, loaded=True)


@app.post("/api/demo/reset")
async def demo_reset(request: Request, loaded: bool = False):
    if is_owner(request):
        def go():
            state.build_owner(reset_jira=True)
            return {"ok": True, "mode": "owner", "status": state.owner_status}
        try:
            return await run_in_threadpool(go)
        except QuotaBusy:
            return JSONResponse(BUSY, status_code=429)
    await run_in_threadpool(state.reset_sandbox, request.state.sid)
    if state.chat:
        await state.chat.forget(request.state.sid)
    return {"ok": True, "mode": "sandbox"}


class ClockIn(BaseModel):
    at: str = "thursday9"


def _clock(at: str) -> dict:
    from .tools.context import ctx

    c = ctx()
    if at == "reset":
        when = default_demo_now(c.anchor())
    elif at == "thursday9":
        when = thursday_9am(c.anchor())
    else:
        when = dt.datetime.fromisoformat(at).astimezone(IST)
    c.store.set_setting("DEMO_NOW", when.isoformat())
    new = run_pass(c.store, when, c.mode, c.session_id)
    return {"ok": True, "now": when.isoformat(), "now_label": when.strftime("%A %-d %b, %-I:%M %p IST"), "new": new}


@app.post("/api/demo/clock")
async def demo_clock(body: ClockIn, request: Request):
    return await threaded(request, _clock, body.at)


P0_SUMMARY = "P0: Duplicate UPI charges spiking in production"


def _raise_p0() -> dict:
    from .ingest import pipeline
    from .tools.context import ctx

    c = ctx()
    t0 = time.perf_counter()
    now = c.now()
    due = now.date().isoformat()
    if c.owner and settings.jira_configured:
        from .integrations import jira

        key = jira.create_issue(P0_SUMMARY, "Customers are being charged twice when UPI payments time out. Raised from the Vaada demo.",
                                "Highest", ["vaada-p0", "owner-neha", "effort-4h"], due=due, issue_type="Bug")
        issues = jira.search()  # Vaada notices the new issue by reading Jira again
        if key not in {i["key"] for i in issues}:  # Jira search is eventually consistent: read the new issue directly
            issues.append(jira.get_issue(key))
        pipeline.ingest_jira_live(c.store, get_ai(), issues)
        simulated = False
    else:
        n = len([j for j in c.store.jira_issues() if j["simulated"] and j["priority"] == "Highest"]) + 1
        key = f"{settings.jira_project_key}-{900 + n}"
        issue = {"key": key, "summary": P0_SUMMARY, "status": "To Do", "priority": "Highest", "owner": "Neha Sharma",
                 "due": due, "updated_at": now.isoformat(), "effort_hours": 4.0, "blocked_by": []}
        pipeline.ingest_jira(c.store, [issue], {}, pipeline.Judge(None), simulated=True)
        simulated = True
    res = core.replan_for_p0(key)
    c.store.set_setting(f"replanned:{key}", "1")
    res.update({"issue_key": key, "simulated": simulated, "total_ms": round((time.perf_counter() - t0) * 1000)})
    if c.owner:
        res["jira_url"] = f"{settings.jira_base_url}/browse/{key}"
    return res


@app.post("/api/demo/p0")
async def demo_p0(request: Request):
    return await threaded(request, _raise_p0)


@app.post("/api/owner/sync")
async def owner_sync(request: Request):
    if not is_owner(request):
        return JSONResponse({"error": "Owner mode only."}, status_code=403)
    try:
        return await run_in_threadpool(state.sync_owner, state.owner_store())
    except QuotaBusy:
        return JSONResponse(BUSY, status_code=429)
