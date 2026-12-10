"""Save dashboard screenshots into docs/."""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8651"
OUT = ROOT / "docs"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(URL)
        page.get_by_text("IFC weld schedule").wait_for(timeout=120_000)
        page.wait_for_timeout(800)

        def tab(name: str):
            page.get_by_role("tab", name=name).click()
            page.wait_for_timeout(700)

        def shot(name: str):
            page.screenshot(path=str(OUT / name), full_page=False)

        shot("model.png")
        tab("2 · Fit-up")
        page.wait_for_timeout(500)
        shot("fitup.png")
        tab("3 · Fabrication card")
        shot("card.png")
        tab("4 · Accuracy")
        shot("accuracy.png")
        browser.close()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
