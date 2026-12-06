"""Build step: read the demo team's files once with Gemini (Flash extraction + embeddings + Flash-Lite merge judge)
and save data/demo/extracted.json. The service replays this file on every start with zero Gemini calls.

    python -m scripts.extract_demo
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.gemini import GeminiAI  # noqa: E402
from app.ingest import pipeline  # noqa: E402
from app.ingest.extract import extract, parse_source_file  # noqa: E402
from app.settings import DATA  # noqa: E402
from app.store.sqlite_store import SqliteStore, slug  # noqa: E402

ANCHOR = dt.date(2026, 12, 7)


def main() -> None:
    ai = GeminiAI()
    print("models:", ai.models)
    roster = [p["name"] for p in json.loads((DATA / "people.json").read_text())["people"]]
    sources = []
    for rel in pipeline.demo_file_list():
        meta = parse_source_file(rel, pipeline.read_demo_file(rel))
        t0 = time.time()
        items = extract(ai, meta["kind"], meta["title"], meta["occurred_at"], meta["text"], roster)
        for i, it in enumerate(items):
            it["id"] = f"{rel}#{i}"
        print(f"{rel}: {len(items)} items in {time.time() - t0:.1f}s")
        for it in items:
            print("   ", it["kind"], "|", it["title"], "|", it["owner"], "|", it["due"], "|", it["confidence"])
        sources.append({"source_id": "s:" + slug(Path(rel).stem), "kind": meta["kind"], "title": meta["title"], "ref": rel,
                        "occurred_at": meta["occurred_at"], "items": items})
    sources.sort(key=lambda s: s["occurred_at"] or "")
    jira = pipeline.seed_issues(ANCHOR)
    keyed = [it for s in sources for it in s["items"] if it["kind"] in ("task", "decision")]
    keyed += [pipeline.jira_to_item(i) for i in jira]
    mat = ai.embed([pipeline.item_text(it) for it in keyed])
    embeddings = {it["id"]: [round(float(x), 5) for x in mat[k]] for k, it in enumerate(keyed)}
    extracted = {"anchor": ANCHOR.isoformat(), "built_at": dt.datetime.now().isoformat(timespec="seconds"),
                 "models": ai.models, "sources": sources, "jira": jira, "embeddings": embeddings, "judge_cache": {}}
    judge = pipeline.Judge(ai, {})
    store = SqliteStore(":memory:")
    pipeline.load_demo(store, ANCHOR, extracted, judge=judge)
    extracted["judge_cache"] = judge.cache
    print("judge decisions:", json.dumps(judge.cache, indent=1))
    (DATA / "extracted.json").write_text(json.dumps(extracted, ensure_ascii=False, indent=1))
    print("tasks:", len(store.tasks()), "decisions:", len(store.decisions()))
    for t in store.tasks():
        ms = store.mentions(t["task_id"])
        print(f"  [{len(ms)}] {t['title']} | {(store.person(t['owner_id']) or {}).get('name')} | {t['due']} | {t['jira_key']} | check={t['needs_check']}")
    for d in store.decisions():
        print("  D:", d["summary"], "|", [s["title"] for s in store.decision_sources(d["decision_id"])])




def rejudge() -> None:
    """Re-run only the merge judge on the existing extraction (no re-extraction)."""
    ai = GeminiAI()
    extracted = json.loads((DATA / "extracted.json").read_text())
    judge = pipeline.Judge(ai, {})
    store = SqliteStore(":memory:")
    pipeline.load_demo(store, ANCHOR, extracted, judge=judge)
    extracted["judge_cache"] = judge.cache
    extracted["models"]["lite"] = ai.models["lite"]
    (DATA / "extracted.json").write_text(json.dumps(extracted, ensure_ascii=False, indent=1))
    for t in store.tasks():
        print(f"  [{len(store.mentions(t['task_id']))}] {t['title']} | {(store.person(t['owner_id']) or {}).get('name')} | {t['due']} | {t['jira_key']}")


if __name__ == "__main__":
    rejudge() if "--rejudge" in sys.argv else main()
