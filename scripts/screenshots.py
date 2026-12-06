"""Screenshot #/ and #/app at 1440px and 390px with Playwright; report console errors.

    python -m scripts.screenshots [base_url] [out_dir]
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "docs/screenshots")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for width, height, tag in [(1440, 900, "1440"), (390, 844, "390")]:
            ctx = b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1 if width > 500 else 2,
                                service_workers="block")
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
            for route, name in [("#/", "landing"), ("#/app", "app")]:
                page.goto(f"{BASE}/{route}", wait_until="networkidle")
                page.wait_for_timeout(1500)
                if name == "landing":  # trigger reveal animations all the way down
                    for y in range(0, 9000, 500):
                        page.mouse.wheel(0, 500)
                        page.wait_for_timeout(120)
                    page.evaluate("scrollTo(0,0)")
                    page.wait_for_timeout(600)
                page.screenshot(path=str(OUT / f"{name}-{tag}.png"), full_page=True)
                print("saved", OUT / f"{name}-{tag}.png")
            ctx.close()
        b.close()
    print("ERRORS:", errors or "none")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
