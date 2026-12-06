"""Create the demo Jira issues (Team Phoenix) in the real Jira project. Idempotent.

    python -m scripts.seed_jira
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.integrations import jira  # noqa: E402
from app.settings import DATA, demo_anchor  # noqa: E402


def main() -> None:
    seed = json.loads((DATA / "jira_seed.json").read_text())
    anchor = demo_anchor()
    existing = {i["summary"]: i for i in jira.search()}
    keymap = {}
    for s in seed["issues"]:
        due = (anchor + dt.timedelta(days=s["due_offset"])).isoformat()
        first = s["owner"].split()[0].lower()
        labels = ["vaada-seed", f"owner-{first}", f"effort-{int(s['effort_hours'])}h"]
        if s["summary"] in existing:
            key = existing[s["summary"]]["key"]
            print("exists", key, s["summary"])
        else:
            key = jira.create_issue(s["summary"], s["description"] + f"\nDemo owner: {s['owner']}.", s["priority"], labels,
                                    due=due, issue_type=s["type"])
            print("created", key, s["summary"])
        keymap[s["key"]] = key
        cur = jira.get_issue(key)
        if cur["due"] != due:
            jira.set_due(key, due)
        if (cur["status"] or "") != s["status"]:
            print("  transition ->", s["status"], jira.transition(key, s["status"]))
    for s in seed["issues"]:
        for b in s.get("blocked_by") or []:
            cur = jira.get_issue(keymap[s["key"]])
            if keymap[b] not in cur["blocked_by"]:
                try:
                    jira.link_blocks(keymap[b], keymap[s["key"]])
                except Exception as e:  # noqa: BLE001
                    print("  link failed:", str(e)[:120])
    mismatch = {k: v for k, v in keymap.items() if k != v}
    print("key map:", keymap)
    if mismatch:
        raise SystemExit(f"Jira keys differ from the demo files: {mismatch}")
    for i in jira.search():
        print(i["key"], i["status"], i["priority"], i["owner"], i["due"], "blocked_by", i["blocked_by"])


if __name__ == "__main__":
    main()
