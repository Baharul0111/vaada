"""Live end-to-end tests against the real services in .env (Gemini, Jira, Gmail, Calendar).

    VAADA_LIVE_TESTS=1 pytest -m live tests/test_live.py -s

They create a real Jira P0, a real Gmail draft and a real Calendar event, check them through the APIs,
then delete them. No email is ever sent: the test event invites nobody.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = [pytest.mark.live, pytest.mark.skipif(not os.environ.get("VAADA_LIVE_TESTS"), reason="set VAADA_LIVE_TESTS=1")]
SOURCE_WORDS = ["stand-up", "standup", "stand up", "planning", "chat", "#payments", "#release", "email", "mail", "jira", "vd-", "design review"]


@pytest.fixture
def real_client():
    from fastapi.testclient import TestClient

    from app import gemini
    from app.main import app
    from app.settings import settings
    from app.state import state

    gemini.set_ai(None)
    state.__init__()
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(settings.db_path + suffix)
        except FileNotFoundError:
            pass
    with TestClient(app) as c:
        yield c
    state.__init__()


def test_live_owner_end_to_end(real_client):
    from app.integrations import calendar, gmail, jira
    from app.settings import settings

    c = real_client
    assert c.post("/api/owner/login", json={"passcode": settings.owner_passcode}).status_code == 200
    assert c.get("/api/state").json()["mode"] == "owner"
    created = {"issue": None, "draft": None, "event": None}
    try:
        # 1. real urgent Jira item is created, noticed (read back from Jira) and re-planned
        r = c.post("/api/demo/p0").json()
        created["issue"] = r["issue_key"]
        assert not r["simulated"]
        issue = jira.get_issue(r["issue_key"])
        assert issue["priority"] == "Highest" and "vaada-p0" in issue["labels"]
        assert r["slipped"] and r["affected"]
        plan = c.get("/api/plan").json()
        assert plan["tasks"][0]["jira_key"] == r["issue_key"]
        print("\nreal P0:", r["issue_key"], "slipped:", [s["title"] for s in r["slipped"]])

        appr = c.get("/api/approvals").json()["approvals"]
        # 2. real Gmail draft saved after approval (never sent)
        heads = next(a for a in appr if a["type"] == "email_draft" and a["status"] == "pending")
        res = c.post(f"/api/approvals/{heads['approval_id']}/approve").json()
        assert res["ok"] and res["status"] == "done" and res["draft_id"]
        created["draft"] = res["draft_id"]
        d = gmail.get_draft(res["draft_id"])
        assert "DRAFT" in d["message"]["labelIds"] and "SENT" not in d["message"]["labelIds"]
        print("real Gmail draft:", res["draft_id"])

        # 3. real Calendar event booked after approval (no invitees in the test, so no email goes out)
        cal = next(a for a in appr if a["type"] == "calendar_event" and a["status"] == "pending")
        assert c.patch(f"/api/approvals/{cal['approval_id']}", json={"invite": []}).json()["ok"]
        res = c.post(f"/api/approvals/{cal['approval_id']}/approve").json()
        assert res["ok"] and res["status"] == "done" and res["event_id"] and res["send_updates"] == "none"
        created["event"] = res["event_id"]
        ev = calendar.get_event(res["event_id"])
        assert ev["status"] == "confirmed" and "checkout" in ev["summary"].lower()
        print("real Calendar event:", ev["start"], ev.get("htmlLink"))
    finally:
        if created["draft"]:
            gmail.delete_draft(created["draft"])
        if created["event"]:
            calendar.delete_event(created["event"])
        if created["issue"]:
            jira.delete_issue(created["issue"])


def _wav_question(text: str, path: Path, lead_s: float = 2.5, tail_s: float = 3.0) -> Path:
    raw = path.with_suffix(".raw.wav")
    subprocess.run(["say", "-o", str(raw), "--data-format=LEI16@16000", text], check=True)
    with wave.open(str(raw)) as w:
        frames = w.readframes(w.getnframes())
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\0\0" * int(16000 * lead_s) + frames + b"\0\0" * int(16000 * tail_s))
    return path


def test_live_voice_answer_names_sources(real_client, tmp_path):
    """Real Gemini Live session through an ephemeral token: speech in, tool call, spoken answer naming sources."""
    from google import genai
    from google.genai import types

    c = real_client
    tok = c.get("/api/live-token").json()
    assert tok["token"].startswith("auth_tokens/")
    wav = _wav_question("What should I do today?", tmp_path / "q.wav", lead_s=0.3, tail_s=2.0)
    with wave.open(str(wav)) as w:
        pcm = w.readframes(w.getnframes())

    async def run():
        client = genai.Client(api_key=tok["token"], http_options={"api_version": "v1alpha"})
        said, tools, first_audio = "", [], None
        async with client.aio.live.connect(model=tok["model"], config=types.LiveConnectConfig(response_modalities=["AUDIO"])) as s:
            for i in range(0, len(pcm), 3200):
                await s.send_realtime_input(audio=types.Blob(data=pcm[i:i + 3200], mime_type="audio/pcm;rate=16000"))
                await asyncio.sleep(0.1)
            sent_at = time.perf_counter()
            for _ in range(6):
                async for m in s.receive():
                    if m.tool_call:
                        resp = []
                        for fc in m.tool_call.function_calls:
                            tools.append(fc.name)
                            out = c.post(f"/api/tools/{fc.name}", json={"args": fc.args or {}, "user_said": "what should I do today"}).json()
                            resp.append(types.FunctionResponse(id=fc.id, name=fc.name, response={"result": out}))
                        await s.send_tool_response(function_responses=resp)
                    sc = m.server_content
                    if sc and sc.output_transcription and sc.output_transcription.text:
                        said += sc.output_transcription.text
                    if sc and sc.model_turn and first_audio is None and any(p.inline_data for p in sc.model_turn.parts):
                        first_audio = time.perf_counter() - sent_at
                if said and tools:
                    break
        return said, tools, first_audio

    said, tools, first_audio = asyncio.run(asyncio.wait_for(run(), 90))
    c.post("/api/live-end", json={"voice_session_id": tok["voice_session_id"]})
    print(f"\nLive model {tok['model']} said: {said!r} tools={tools} first audio {first_audio}")
    assert set(tools) & {"get_plan", "get_context"}
    assert any(w in said.lower() for w in SOURCE_WORDS), said


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.mark.browser
def test_live_browser_voice_with_fake_microphone(tmp_path):
    """Real Chromium, real page, fake microphone playing a spoken question: the orb starts a Gemini Live session,
    the tool call reaches the server, Vaada answers out loud with captions; first-audio latency is recorded."""
    from playwright.sync_api import sync_playwright

    port = _free_port()
    env = {**os.environ, "VAADA_SECURE_COOKIES": "false", "VAADA_DB_PATH": str(tmp_path / "o.db"),
           "VAADA_OWNER_INGEST_ON_START": "false"}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wav = _wav_question("What should I do today?", tmp_path / "q.wav")
    try:
        for _ in range(60):
            try:
                import requests

                if requests.get(f"http://127.0.0.1:{port}/healthz", timeout=1).ok:
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                        f"--use-file-for-fake-audio-capture={wav}%noloop", "--autoplay-policy=no-user-gesture-required"])
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, permissions=["microphone"], service_workers="block")
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/#/app", wait_until="networkidle")
            page.wait_for_function("window.vaadaVoice !== undefined")
            page.click("#orb")
            page.wait_for_function("window.vaadaVoice.active === true", timeout=30000)
            page.wait_for_function("window.vaadaVoice.metrics.botTurns.length > 0 && window.vaadaVoice.metrics.toolCalls.length > 0",
                                   timeout=60000)
            m = page.evaluate("window.vaadaVoice.metrics")
            captions = page.inner_text("#transcript")
            page.screenshot(path=str(tmp_path / "voice.png"))
            page.click("#orb")
            b.close()
        print("\nbrowser voice:", m, "\ncaptions:", captions[:600])
        assert set(m["toolCalls"]) & {"get_plan", "get_context"}
        assert "today" in captions.lower() and len(captions) > 120, captions  # live captions both ways
        bot = " ".join(m["botTurns"]).lower()
        assert any(w in bot for w in SOURCE_WORDS), bot
        assert not errors, errors
        if m["latencies"]:
            lat = sorted(m["latencies"])
            out = {"median_s": round(lat[len(lat) // 2] / 1000, 2), "n": len(lat), "all_ms": lat,
                   "model": json.loads(__import__("requests").get(f"http://127.0.0.1:{port}/api/state").text)["models"]["live"],
                   "how": "Chromium fake microphone; from end of speech to first audio chunk, including the tool call"}
            (ROOT / "eval" / "voice_latency.json").write_text(json.dumps(out, indent=1))
    finally:
        srv.terminate()
