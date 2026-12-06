"""Checks the public deployment and GitHub page (no sign-in).

    VAADA_URL=https://vaada-kqhl.onrender.com pytest -m deployed tests/test_deployed.py
"""
from __future__ import annotations

import os

import pytest
import requests

URL = os.environ.get("VAADA_URL", "").rstrip("/")
pytestmark = [pytest.mark.deployed, pytest.mark.skipif(not URL, reason="set VAADA_URL")]


def test_public_link_opens_and_sandbox_works():
    s = requests.Session()
    r = s.get(URL + "/", timeout=120)  # free server may need ~1 minute to wake
    assert r.status_code == 200 and "<title>Vaada" in r.text and "Waking up the free server" in r.text
    assert s.get(URL + "/static/kit/css/base.css", timeout=60).status_code == 200
    st = s.get(URL + "/api/state", timeout=60).json()
    assert st["ready"] and st["mode"] == "sandbox" and st["counts"]["tasks"] >= 15
    assert st["models"]["live"]  # model listing works from the server's region
    p0 = s.post(URL + "/api/demo/p0", timeout=60).json()
    assert p0["simulated"] and p0["slipped"]
    s.post(URL + "/api/demo/reset", timeout=60)


def test_github_page_is_public():
    r = requests.get("https://github.com/Baharul0111/vaada", timeout=30)
    assert r.status_code == 200 and "vaada" in r.text.lower()
    readme = requests.get("https://raw.githubusercontent.com/Baharul0111/vaada/main/README.md", timeout=30).text
    assert "Measured results" in readme and "onrender.com" in readme
