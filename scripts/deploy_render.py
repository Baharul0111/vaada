"""Create (or update) the Render Free web service 'vaada' through the Render API. Idempotent.
Plan free, region singapore, Docker runtime, all env vars set, auto-deploy on push. Never prints secrets.

    python -m scripts.deploy_render [--wait]
"""
from __future__ import annotations

import os
import secrets
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import dotenv_values  # noqa: E402

API = "https://api.render.com/v1"
REPO = "https://github.com/Baharul0111/vaada"
NAME = "vaada"
REGION = os.environ.get("RENDER_REGION", "virginia")
ENV_KEYS = ["GEMINI_API_KEY", "OWNER_GOOGLE_EMAIL", "GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET",
            "GOOGLE_OAUTH_REFRESH_TOKEN", "JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_PROJECT_KEY",
            "OWNER_PASSCODE", "DEMO_ATTENDEE_EMAILS"]


def env() -> dict:
    vals = {**dotenv_values(Path(__file__).resolve().parent.parent / ".env"), **os.environ}
    return {k: (vals.get(k) or "").strip() for k in ENV_KEYS + ["RENDER_API_KEY"]}


def main() -> None:
    e = env()
    h = {"Authorization": f"Bearer {e['RENDER_API_KEY']}", "Accept": "application/json", "Content-Type": "application/json"}
    owner = requests.get(f"{API}/owners?limit=20", headers=h, timeout=30).json()[0]["owner"]["id"]
    services = requests.get(f"{API}/services?name={NAME}&limit=20", headers=h, timeout=30).json()
    svc = next((s["service"] for s in services if s["service"]["name"] == NAME), None)
    env_vars = [{"key": k, "value": e[k]} for k in ENV_KEYS if e[k]]
    env_vars.append({"key": "VAADA_VOICE_ENABLED", "value": "true"})
    if svc is None:
        env_vars.append({"key": "SESSION_SECRET", "value": secrets.token_hex(32)})
        body = {
            "type": "web_service", "name": NAME, "ownerId": owner, "repo": REPO, "branch": "main", "autoDeploy": "yes",
            "serviceDetails": {"runtime": "docker", "plan": "free", "region": REGION, "healthCheckPath": "/healthz",
                               "envSpecificDetails": {"dockerfilePath": "./Dockerfile", "dockerContext": "."}},
            "envVars": env_vars,
        }
        r = requests.post(f"{API}/services", headers=h, json=body, timeout=60)
        if r.status_code >= 400:
            raise SystemExit(f"Render API {r.status_code}: {r.text[:400]}")
        svc = r.json()["service"]
        print("created service", svc["id"])
    else:
        cur = requests.get(f"{API}/services/{svc['id']}/env-vars?limit=100", headers=h, timeout=30).json()
        cur_keys = {c["envVar"]["key"]: c["envVar"]["value"] for c in cur}
        env_vars.append({"key": "SESSION_SECRET", "value": cur_keys.get("SESSION_SECRET") or secrets.token_hex(32)})
        r = requests.put(f"{API}/services/{svc['id']}/env-vars", headers=h, json=env_vars, timeout=60)
        if r.status_code >= 400:
            raise SystemExit(f"Render API {r.status_code}: {r.text[:400]}")
        print("updated env vars on", svc["id"], "plan:", svc["serviceDetails"].get("plan"), "region:", svc["serviceDetails"].get("region"))
        if "--deploy" in sys.argv:
            requests.post(f"{API}/services/{svc['id']}/deploys", headers=h, json={}, timeout=60)
    url = svc["serviceDetails"].get("url")
    print("url:", url)
    if "--suspend-other" in sys.argv:
        for s in requests.get(f"{API}/services?limit=50", headers=h, timeout=30).json():
            o = s["service"]
            if o["repo"] == REPO and o["id"] != svc["id"] and o.get("suspended") != "suspended":
                requests.post(f"{API}/services/{o['id']}/suspend", headers=h, timeout=30)
                print("suspended old service", o["id"], o["serviceDetails"].get("region"))
    if "--wait" in sys.argv:
        for _ in range(120):
            d = requests.get(f"{API}/services/{svc['id']}/deploys?limit=1", headers=h, timeout=30).json()
            st = d[0]["deploy"]["status"] if d else "none"
            print("deploy status:", st, flush=True)
            if st in ("live", "build_failed", "update_failed", "canceled", "deactivated"):
                break
            time.sleep(15)
    print("LIVE:", url)


if __name__ == "__main__":
    main()
