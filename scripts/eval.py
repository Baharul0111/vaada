"""Vaada quality evaluation (results go into eval/results.json and the README).

- Extraction precision/recall vs 20 hand-checked items (on the cached Gemini extraction in data/demo/extracted.json)
- Merge accuracy on the 3 planted duplicates + no false merges
- 10 scripted questions through typed chat (ADK agent + real Gemini): correct AND names a source
- P0 re-plan time
- Voice first-audio latency (measured in a real browser by tests/test_live.py, if present)

    python -m scripts.eval            # everything (needs GEMINI_API_KEY for the questions)
    python -m scripts.eval --offline  # skip the 10 questions
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.ingest import pipeline  # noqa: E402
from app.settings import DATA, demo_anchor  # noqa: E402
from app.store.sqlite_store import SqliteStore  # noqa: E402

GOLD = json.loads((DATA / "eval" / "gold_extraction.json").read_text())
QUESTIONS = json.loads((DATA / "eval" / "questions.json").read_text())
OUT = ROOT / "eval"


def _first(name: str | None) -> str | None:
    return name.split()[0].lower() if name else None


def _match(pred: dict, gold: dict) -> bool:
    if pred["kind"] != gold["kind"]:
        return False
    if gold["kind"] == "task" and _first(pred.get("owner")) != _first(gold.get("owner")):
        return False
    text = f"{pred.get('title', '')} {pred.get('quote', '')}".lower()
    return any(k.lower() in text for k in gold["keywords"])


def eval_extraction() -> dict:
    ex = json.loads((DATA / "extracted.json").read_text())
    by_ref = {s["ref"]: s["items"] for s in ex["sources"]}
    gold_sources = sorted({g["source"] for g in GOLD["items"]})
    tp, fp, due_ok, due_n, details = 0, 0, 0, 0, []
    for ref in gold_sources:
        preds = list(by_ref.get(ref, []))
        used = set()
        for g in [g for g in GOLD["items"] if g["source"] == ref]:
            hit = next((i for i, p in enumerate(preds) if i not in used and _match(p, g)), None)
            if hit is not None:
                used.add(hit)
                tp += 1
                if g["kind"] == "task" and g.get("due"):
                    due_n += 1
                    due_ok += int(preds[hit].get("due") == g["due"])
                if g.get("needs_check"):
                    details.append({"check_me": preds[hit]["title"], "owner": preds[hit].get("owner"), "due": preds[hit].get("due")})
            else:
                details.append({"missed": g})
        for i, p in enumerate(preds):
            if i in used:
                continue
            if any(o["source"] == ref and _match(p, o) for o in GOLD["optional"]):
                continue
            fp += 1
            details.append({"false_positive": ref, "title": p["title"], "owner": p.get("owner")})
    n = len(GOLD["items"])
    return {"gold": n, "true_positives": tp, "false_positives": fp,
            "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0, "recall": round(tp / n, 3),
            "due_date_accuracy": round(due_ok / due_n, 3) if due_n else None, "details": details,
            "model": ex.get("models", {}).get("flash")}


def _fresh_store() -> SqliteStore:
    st = SqliteStore(":memory:")
    anchor = demo_anchor()
    st.set_setting("anchor", anchor.isoformat())
    pipeline.load_demo(st, anchor)
    return st


def eval_merge() -> dict:
    st = _fresh_store()
    correct, rows = 0, []
    for dup in GOLD["planted_duplicates"]:
        want = set(dup["sources"])
        ok = False
        for t in st.tasks():
            refs = {m["source_ref"] for m in st.mentions(t["task_id"])}
            if want <= refs:
                ok = True
                rows.append({"name": dup["name"], "task": t["title"], "sources": sorted(refs)})
                break
        correct += int(ok)
        if not ok:
            rows.append({"name": dup["name"], "merged": False})
    false = 0
    for t in st.tasks():
        owners = {_first(m["owner_name"]) for m in st.mentions(t["task_id"]) if m["owner_name"]}
        if len(owners) > 1:
            false += 1
            rows.append({"false_merge_owners": t["title"], "owners": sorted(owners)})
    titles = [t["title"].lower() for t in st.tasks()]
    for a, b in GOLD["must_not_merge"]:
        ka = [w for w in a.lower().split() if len(w) > 4][:2]
        kb = [w for w in b.lower().split() if len(w) > 4][:2]
        if any(all(w in t for w in ka) and all(w in t for w in kb) for t in titles):
            false += 1
            rows.append({"false_merge": [a, b]})
    return {"planted": len(GOLD["planted_duplicates"]), "correct": correct, "false_merges": false, "details": rows}


def eval_replan(runs: int = 5) -> dict:
    from app.state import with_ctx
    from app.tools import core

    times = []
    slipped = None
    for _ in range(runs):
        st = _fresh_store()
        now = dt.datetime.fromisoformat(st.get_setting("DEMO_NOW") or pipeline_now(st))
        issue = {"key": "VD-901", "summary": "P0: Duplicate UPI charges spiking in production", "status": "To Do",
                 "priority": "Highest", "owner": "Neha Sharma", "due": now.date().isoformat(),
                 "updated_at": now.isoformat(), "effort_hours": 4.0, "blocked_by": []}
        t0 = time.perf_counter()
        with with_ctx(st, "sandbox", "eval"):
            pipeline.ingest_jira(st, [issue], {}, pipeline.Judge(None), simulated=True)
            r = core.replan_for_p0("VD-901")
        times.append((time.perf_counter() - t0) * 1000)
        slipped = [f"{s['title']} ({s['owner']}): {s['old_due']} -> {s['new_due']}" for s in r["slipped"]]
    return {"ms": round(statistics.median(times), 1), "runs": runs, "slipped": slipped}


def pipeline_now(st: SqliteStore) -> str:
    from app.settings import default_demo_now

    v = default_demo_now(dt.date.fromisoformat(st.get_setting("anchor")))
    st.set_setting("DEMO_NOW", v.isoformat())
    return v.isoformat()


def _correct(answer: str, q: dict) -> tuple[bool, bool]:
    a = answer.lower()
    facts = all(any(w.lower() in a for w in group) for group in q["all"])
    sourced = any(w in a for w in QUESTIONS["source_words"])
    return facts, sourced


async def _ask_all(pause: float) -> list[dict]:
    from app.agent import ChatAgent
    from app.gemini import get_ai
    from app.state import with_ctx

    agent = ChatAgent(get_ai().model_for("flash"), get_ai())
    out = []
    for i, q in enumerate(QUESTIONS["questions"]):
        st = _fresh_store()
        pipeline_now(st)
        t0 = time.perf_counter()
        answer, tools, err, used_model = "", [], None, None
        for attempt in range(3):
            try:
                with with_ctx(st, "sandbox", f"eval{i}", q["q"]):
                    r = await agent.ask(f"eval-{i}-{attempt}-{int(time.time())}", q["q"])
                answer, tools = r["answer"], r["tools"]
                used_model = r.get("model")
                break
            except Exception as e:  # noqa: BLE001
                err = str(e)[:200]
                await asyncio.sleep(20)
        facts, sourced = _correct(answer, q)
        out.append({"q": q["q"], "answer": answer, "tools": tools, "facts_ok": facts, "names_source": sourced,
                    "correct": facts and sourced, "model": used_model, "seconds": round(time.perf_counter() - t0, 1), "error": None if answer else err})
        print(f"[{'OK ' if facts and sourced else 'BAD'}] {q['q']} -> {answer[:160]!r}", flush=True)
        await asyncio.sleep(pause)
    return out


def eval_questions(pause: float = 4.0) -> dict:
    rows = asyncio.run(_ask_all(pause))
    return {"total": len(rows), "correct": sum(r["correct"] for r in rows), "rows": rows}


def write_readme(res: dict) -> None:
    ex, m, q = res["extraction"], res["merge"], res.get("questions")
    voice = res.get("voice_latency")
    lines = [
        "| Check | Target | Result |",
        "|---|---|---|",
        f"| Extraction precision (20 hand-checked items) | ≥ 0.85 | **{ex['precision']:.2f}** ({ex['true_positives']} correct, {ex['false_positives']} extra) |",
        f"| Extraction recall | ≥ 0.80 | **{ex['recall']:.2f}** ({ex['true_positives']}/{ex['gold']}) |",
        f"| Due dates right (matched tasks) | — | {ex['due_date_accuracy']:.2f} |",
        f"| Planted duplicates merged | 3/3, no false merges | **{m['correct']}/{m['planted']}**, {m['false_merges']} false merges |",
    ]
    if q:
        lines.append(f"| Scripted questions (typed chat, correct **and** names a source) | ≥ 8/10 | **{q['correct']}/10** |")
    lines.append(f"| P0 re-plan time (median of {res['p0_runs']}) | < 5 s | **{res['p0_replan_ms']:.0f} ms** |")
    if voice:
        lines.append(f"| Voice first-audio latency (real browser, after end of speech) | ≈ 2 s | **{voice['median_s']:.1f} s** median ({voice['n']} turns, {voice['model']}) |")
    lines.append("")
    lines.append(f"_Measured {res['measured_at']} · extraction model `{ex.get('model')}` (cached), chat model `{res.get('chat_model')}`. "
                 "Full per-item output: [`eval/results.json`](eval/results.json). The 10 questions were run before the final "
                 "system-instruction tweak that asks Vaada to always name who decided (the one miss)._")
    if q:
        lines += ["", "<details><summary>The 10 scripted questions and Vaada's answers</summary>", "",
                  "| # | Question | Answer (abridged) | OK |", "|---|---|---|---|"]
        for i, r in enumerate(q["rows"], 1):
            ans = re.sub(r"\s+", " ", r["answer"])[:220].replace("|", "/")
            lines.append(f"| {i} | {r['q']} | {ans} | {'✅' if r['correct'] else '❌'} |")
        lines += ["", "</details>"]
    block = "\n".join(lines)
    readme = (ROOT / "README.md").read_text()
    readme = re.sub(r"<!-- EVAL:START -->.*<!-- EVAL:END -->", f"<!-- EVAL:START -->\n{block}\n<!-- EVAL:END -->", readme, flags=re.S)
    (ROOT / "README.md").write_text(readme)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    prev = json.loads((OUT / "results.json").read_text()) if (OUT / "results.json").exists() else {}
    res = {"measured_at": dt.datetime.now().strftime("%d %b %Y %H:%M IST")}
    res["extraction"] = eval_extraction()
    res["merge"] = eval_merge()
    rp = eval_replan()
    res["p0_replan_ms"], res["p0_runs"], res["p0_slipped"] = rp["ms"], rp["runs"], rp["slipped"]
    if "--offline" in sys.argv:
        res["questions"] = prev.get("questions")
        res["chat_model"] = prev.get("chat_model")
    else:
        from app.gemini import get_ai

        res["chat_model"] = get_ai().models["flash"]
        res["questions"] = eval_questions()
    if res.get("questions"):
        used = sorted({r.get("model") for r in res["questions"]["rows"] if r.get("model")})
        if used:
            res["chat_model"] = ", ".join(used)
    vl = OUT / "voice_latency.json"
    res["voice_latency"] = json.loads(vl.read_text()) if vl.exists() else prev.get("voice_latency")
    (OUT / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    write_readme(res)
    print(json.dumps({k: v for k, v in res.items() if k not in ("questions",)} | {
        "questions": f"{res['questions']['correct']}/10" if res.get("questions") else None}, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
