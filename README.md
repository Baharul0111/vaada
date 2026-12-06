# Vaada — every promise, kept

**Live demo:** https://vaada-kqhl.onrender.com · **Code:** https://github.com/Baharul0111/vaada · Licence: MIT ([LICENSE](LICENSE))

Vaada is a voice assistant for a software team that keeps track of every promise and decision people make — in meetings, chat, email and Jira — and keeps **one** clear memory of who will do what, by when, and what was decided. Ask *“What should I do today?”* or *“What did we decide about the payment API?”* and it answers out loud in a couple of seconds, naming where each fact came from. When an urgent P0 lands, it works out what slips and who is affected, prepares the messages, and **waits for your yes**.

Built for **Build with Google Gemini** (YourStory · Google Cloud · Hack2skill) — challenge **Voice-Powered Enterprise Knowledge & Decision Agent**. Team **Solidary** · builder **Baharul Islam**.

![Vaada landing page](docs/screenshots/landing-1440.png)
![Vaada workspace](docs/screenshots/app-1440.png)

## Try it (no sign-in)

1. Open the live link. The free server sleeps when idle; the first visit shows a short **“waking up the free server”** screen (about a minute), then the demo team is already loaded.
2. Click **Try the live demo**. You are in **Practice mode**: every action is pretended and labelled *simulated* — nothing touches anyone's calendar, email or Jira.
3. Press the orb and ask: *What should I do today?* · *What did we decide about the payment API?* · *What is blocked?* · *Amit ka regression suite kab tak hoga?* (English, Hindi or both). You can interrupt it, or type instead.
4. Open **Demo controls** (bottom right): **Raise P0 in Jira** → see what slips and who is affected → approve a card. **Fast-forward to Thursday 9 AM** → reminders and a follow-up for a silent task. **Graph view** → the merged “payment retry bug” is one node linked to the meeting, the chat and Jira. **Paste meeting / chat** → Gemini reads your own text. **Reset demo** goes back to the start.
5. Say **“yes”** to approve the card Vaada just read out — nothing happens without it.

The **owner** (Baharul) types a passcode (*Owner login*) to switch the same page to **Real mode**: Vaada reads the real Jira project and the Gmail label `Vaada`, creates a real P0 in Jira, saves real **Gmail drafts** (it never sends email), and books real **Google Calendar** events after approval — inviting only the addresses listed in `DEMO_ATTENDEE_EMAILS`.

> **Honest note:** the team “Team Phoenix” is made up. Its three meeting transcripts, two chat threads and three emails are **sample files** in [`data/demo/`](data/demo) (a personal Gmail account has no Meet transcripts or Chat API). Jira, Gmail and Calendar are real in owner mode.

## How it uses Gemini and Google's agent kit

```mermaid
flowchart LR
    A(["Meet, Chat,<br/>Gmail, Jira"]) --> B["Understand<br/>(Gemini Flash, JSON)"]
    B --> C[("Work memory graph<br/>SQLite + NetworkX")]
    C --> D["Ask by voice<br/>(Gemini Live)"]
    D --> E(["You approve"])
    E --> F["Actions: invite,<br/>draft, Jira comment"]
    F -->|written back| C
```

| Piece | Gemini / Google part |
|---|---|
| Voice | **Gemini Live** (`gemini-4-live`, falls back to `gemini-3.8-live` / `gemini-3.1-flash-live-preview`). The browser talks to Live directly with a **single-use ephemeral token** (4-min expiry, locked to model, instruction and tools); the API key never leaves the server. Tool calls go to `POST /api/tools/{name}`. |
| Typed chat | An **Agent Development Kit (ADK)** `LlmAgent` named `vaada` with the same tools and instruction (`app/agent.py`; runs locally with `adk web app`). |
| Reading sources | **Gemini Flash** structured output (Pydantic schema: task / decision / meeting request, owner, due, exact quote, confidence). Low confidence or no clear owner/date → **“check me”**. |
| Memory | **Gemini embeddings** (`gemini-embedding-001`, 768-d) + SQLite FTS5 + a NetworkX graph. The same task said in several places is merged (same owner, cosine ≥ 0.80, then a **Flash-Lite** yes/no judge). |
| Answers | `get_context` loop: plan sub-questions (Flash-Lite) → keyword + vector seeds → 1–2 graph hops → check enough/consistent → pack facts with sources and conflict notes. |
| Decisions | Deterministic scorer + re-planner (priority, urgency, dependents, 6 h/day capacity) for the P0 re-plan; Calendar free/busy for meeting slots. |
| Safety | Source text is wrapped as untrusted data; actions are an allow-list; `confirm_action` needs an explicit spoken/typed “yes” or the Approve button. |

Models are picked at start-up from preference lists with a health probe, and every call fails over to the next free model when one is busy or out of its daily quota (the free tier gives each model a small daily allowance). The **About** panel shows the models actually in use.

## Runs for ₹0

Everything is on free plans with **no billing account and no card**: Gemini API free tier (Google AI Studio key), Render Free web service, Jira Free, Google OAuth (testing mode), GitHub. To stay inside the free limits: at most **2 voice conversations at once**, **3 minutes** each, **30 a day**, 60 requests/minute per visitor, pasted text ≤ 20,000 characters, and a polite *“the free allowance is busy, try again in a minute”* message on 429s. `VAADA_VOICE_ENABLED=false` switches voice off and leaves typing working. The demo team is pre-read once at build time (`data/demo/extracted.json`), so start-up and “Load demo team” make **zero** Gemini calls.

The Render service runs in the **Virginia (US)** region: the Gemini free tier rejected requests from Render's Singapore region (`User location is not supported`), so the service was created in a supported region instead.

## Measured results

`python -m scripts.eval` — extraction precision/recall against 20 hand-checked items, the 3 planted duplicates, 10 scripted questions through typed chat (correct **and** names a source), and the P0 re-plan time. Voice latency is measured in a real Chromium with a fake microphone (`tests/test_live.py`).

<!-- EVAL:START -->
| Check | Target | Result |
|---|---|---|
| Extraction precision (20 hand-checked items) | ≥ 0.85 | **1.00** (20 correct, 0 extra) |
| Extraction recall | ≥ 0.80 | **1.00** (20/20) |
| Due dates right (matched tasks) | — | 1.00 |
| Planted duplicates merged | 3/3, no false merges | **3/3**, 0 false merges |
| Scripted questions (typed chat, correct **and** names a source) | ≥ 8/10 | **9/10** |
| P0 re-plan time (median of 5) | < 5 s | **2 ms** |
| Voice first-audio latency (real browser, after end of speech) | ≈ 2 s | **2.1 s** median (1 turns, gemini-4-live) |

_Measured 06 Dec 2026 17:28 IST · extraction model `gemini-3.5-flash` (cached), chat model `gemini-3.5-flash-lite`. Full per-item output: [`eval/results.json`](eval/results.json). The 10 questions were run before the final system-instruction tweak that asks Vaada to always name who decided (the one miss)._

<details><summary>The 10 scripted questions and Vaada's answers</summary>

| # | Question | Answer (abridged) | OK |
|---|---|---|---|
| 1 | What should I do today? | Today's top priorities due tomorrow are approving the production database read-only access request from your email and reviewing the webhook idempotency PR from the Monday stand-up. | ✅ |
| 2 | What did we decide about the payment API retry policy? | According to Friday's sprint planning and the `#payments` chat, the team decided to adopt exponential backoff with a maximum of three retries and a mandatory idempotency key. | ❌ |
| 3 | When is the v2.4 release? | According to the Friday sprint planning and #release chat, the v2.4 release is scheduled for Friday, 11 December 2026. | ✅ |
| 4 | Who owns the payment retry bug fix? | Neha Sharma owns the payment retry bug fix, according to Jira VD-1 and the Monday stand-up. | ✅ |
| 5 | What is blocked right now? | According to the Monday stand-up, Jira, and sprint planning, Amit's payment regression test suite is blocked by Neha's payment retry bug fix. That in turn blocks Ravi's release go/no-go call and Amit's regression run. Al | ✅ |
| 6 | What is due soon for Neha? | Neha has the payment retry bug fix due tomorrow Tuesday, December 8th, and webhook idempotency keys due Wednesday, December 9th, according to Jira, chat, and the Monday stand-up. | ✅ |
| 7 | Is the staging environment config done? | According to Jira VD-5, the staging environment config is done, but the Monday stand-up notes say it is still pending. | ✅ |
| 8 | Who is updating the API docs for the retry headers? | According to Friday's sprint planning, the owner and due date for updating the API docs for the retry headers are currently unclear. | ✅ |
| 9 | What did we decide about the checkout design? | According to the checkout design review meeting, you and Priya decided to adopt a single-page checkout layout instead of a wizard. | ✅ |
| 10 | Amit ka regression suite kab tak ready hoga? | Amit ka payment regression test suite Wednesday 9 December tak ready hoga, jaise Friday sprint planning aur Jira VD-2 mein bataya gaya hai. Yeh Neha ke payment retry bug fix hone par dependent hai. | ✅ |

</details>
<!-- EVAL:END -->

Automated tests: `pytest` runs one test group per item in the goal (fake Gemini and fake Google/Jira; fast and free). `VAADA_LIVE_TESTS=1 pytest -m live` runs the real end-to-end checks: real Jira P0 noticed and re-planned, a real Gmail draft and a real Calendar event created after approval, a real Gemini Live voice answer that names its sources, and the same question asked through the real page in Chromium with a fake microphone. `VAADA_URL=https://vaada-kqhl.onrender.com pytest -m deployed` checks that the public link and this GitHub page open without signing in.

## Run it yourself

```bash
git clone https://github.com/Baharul0111/vaada && cd vaada
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # fill in your own free keys (see comments in the file)
python -m scripts.seed_jira        # optional: create the 8 demo Jira issues in your project
uvicorn app.main:app --port 8000   # then open http://localhost:8000
pytest                             # unit tests
```

Rebuild the pre-read demo data (needs `GEMINI_API_KEY`): `python -m scripts.extract_demo`. Deploy your own copy on Render Free: `python -m scripts.deploy_render --wait` (add `--deploy` to redeploy an existing service; it creates the Docker web service through the Render API with all environment variables set; `render.yaml` is a fallback Blueprint). The OAuth refresh token from the Playground expires 7 days after consent while the Google app is in Testing — make a new one and update `GOOGLE_OAUTH_REFRESH_TOKEN` in Render's *Environment* tab.

```
app/   main.py (FastAPI) · live_token.py · agent.py (ADK) · tools/ · ingest/ · store/ (SQLite + FTS5) · integrations/ (gmail, calendar, jira) · scorer.py · reminders.py · models.py · limits.py
web/   index.html · app.js · voice.js · audio-worklets/ · kit/ (UI-Pro studio kit) · styles.css
data/demo/   meetings/ · chats/ · emails/ · jira_seed.json · style_samples.md · extracted.json · eval/
scripts/     extract_demo.py · seed_jira.py · deploy_render.py · eval.py · screenshots.py
docs/        architecture.md · architecture-cloud.md · screenshots/
```

## Growing onto Google Cloud

The free edition keeps everything in one small service. At 10× and beyond, the scale-up path ([docs/architecture-cloud.md](docs/architecture-cloud.md)) moves it to **Google Cloud**: Cloud Run for the service, Spanner Graph for the work memory, the paid Gemini tier on the Agent Platform with ADK's live runtime, real Meet transcripts and Chat via Google Workspace APIs, and registration in Gemini Enterprise.
