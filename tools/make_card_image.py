#!/usr/bin/env python3
"""Regenerate static/img/card.png, the preview image shown when the site is
shared on LinkedIn, Slack, Mastodon and similar.

Optional. Run it now and then, after the publication plot has changed:

    pip install playwright && playwright install chromium
    python build.py
    python tools/make_card_image.py
    python build.py
"""
import functools
import http.server
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
TARGET = ROOT / "static" / "img" / "card.png"

# Show only the card, edge to edge, without the links and the QR code.
CSS = """
.top, .foot, .skip, .card__qr, .card__mail, .card__actions, .card__links, .card__plotlink { display: none !important; }
.wrap { max-width: none !important; padding: 0 !important; }
.card { margin: 0 !important; border-radius: 0 !important; min-height: 630px; padding: 64px 72px !important; align-content: space-between; }
.card h1 { font-size: 104px !important; }
.card__role { font-size: 34px !important; }
.card__tagline { font-size: 26px !important; max-width: 820px !important; }
.card__plotnote, .plot__ticks { font-size: 20px !important; }
.plot { --dot: 14px !important; --gap: 5px !important; }
.dot { animation: none !important; }
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def main() -> None:
    handler = functools.partial(QuietHandler, directory=str(SITE))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1200, "height": 630}, color_scheme="light")
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/", wait_until="networkidle")
            page.add_style_tag(content=CSS)
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(300)
            TARGET.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(TARGET), clip={"x": 0, "y": 0, "width": 1200, "height": 630})
            browser.close()
    finally:
        server.shutdown()
    print(f"Wrote {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
