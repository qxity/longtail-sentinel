"""Screenshot the dashboard (desktop + mobile) and the daily brief.

Run: python3 shot.py   (needs Playwright chromium, already installed)
"""
import html as _html
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
SHOTS = ROOT / "screenshots"


def brief_html() -> str:
    body = []
    for line in (OUT / "brief.md").read_text().splitlines():
        if line.startswith("## "):
            body.append(f"<h2>{_html.escape(line[3:])}</h2>")
        elif line.startswith("# "):
            body.append(f"<h1>{_html.escape(line[2:])}</h1>")
        elif line.startswith("- "):
            body.append(f"<li>{_html.escape(line[2:])}</li>")
        elif line == "---":
            body.append("<hr>")
        elif line.strip():
            body.append(f"<p>{_html.escape(line)}</p>")
    return ("<!doctype html><html><head><meta charset=utf-8><style>"
            "body{font-family:system-ui,sans-serif;max-width:760px;margin:24px auto;"
            "padding:0 16px}h1{font-size:1.5em}h2{font-size:1.15em;margin-top:1.2em}"
            "li{margin:2px 0}</style></head><body>"
            + "\n".join(body) + "</body></html>")


def main():
    SHOTS.mkdir(exist_ok=True)
    (ROOT / "output" / "brief.html").write_text(brief_html())
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        pg.goto((OUT / "dashboard.html").as_uri())
        pg.wait_for_timeout(400)
        pg.screenshot(path=str(SHOTS / "dashboard-desktop.png"), full_page=True)
        pg2 = b.new_page(viewport={"width": 390, "height": 844})
        pg2.goto((OUT / "dashboard.html").as_uri())
        pg2.wait_for_timeout(400)
        pg2.screenshot(path=str(SHOTS / "dashboard-mobile.png"), full_page=True)
        pg3 = b.new_page(viewport={"width": 900, "height": 1000})
        pg3.goto((OUT / "brief.html").as_uri())
        pg3.wait_for_timeout(400)
        pg3.screenshot(path=str(SHOTS / "brief.png"), full_page=True)
        b.close()
    for f in sorted(SHOTS.glob("*.png")):
        print(f.name, f.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
