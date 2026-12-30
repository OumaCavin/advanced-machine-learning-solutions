#!/usr/bin/env python3
"""End-to-end smoke test and screenshot capture for the SDS 6217 Question Atlas."""
import functools
import http.server
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

APP_DIR = Path("/workspace/app")
BASE = "http://127.0.0.1:8765"
SHOTS = Path("/workspace/screenshots")
SHOTS.mkdir(parents=True, exist_ok=True)

console_errors = []
failed_requests = []


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=str(APP_DIR))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("127.0.0.1", 8765), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def scroll_to(page, selector, offset=70):
    """Scroll deterministically: kill smooth behaviour, jump, then settle."""

    page.evaluate(
        """([selector, offset]) => {
            document.documentElement.style.scrollBehavior = 'auto';
            const el = document.querySelector(selector);
            if (el) { window.scrollTo(0, el.offsetTop - offset); }
        }""",
        [selector, offset],
    )
    page.wait_for_timeout(320)


def capture(page, selector, path, offset=70):
    scroll_to(page, selector, offset)
    page.screenshot(path=str(path))


def run():
    httpd = start_server()
    print("server started on", BASE)
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 950}, device_scale_factor=2)
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed_requests.append(f"{r.url} :: {r.failure}"))

        print("== loading", BASE)
        resp = page.goto(BASE, wait_until="networkidle", timeout=60000)
        print("   HTTP status:", resp.status)

        page.wait_for_selector("#heroStats .stat-value", timeout=20000)
        print("   hero stats:", page.eval_on_selector_all("#heroStats .stat-value", "els => els.map(e => e.textContent)"))
        page.wait_for_selector("#kpiRow .kpi-value", timeout=20000)
        print("   kpis:", page.eval_on_selector_all("#kpiRow .kpi-value", "els => els.map(e => e.textContent)"))
        print("   charts rendered:", page.eval_on_selector_all("#themeChart svg, #classChart svg, #clusterChart svg", "els => els.length"))

        page.wait_for_selector("#inventoryBody tr", timeout=20000)
        print("   inventory rows:", page.eval_on_selector_all("#inventoryBody tr", "els => els.length"),
              "|", page.inner_text("#resultCount").replace("\n", " "))
        print("   cluster cards:", page.eval_on_selector_all("#clusterGrid .cluster", "els => els.length"))

        page.fill("#inventorySearch", "reinforcement learning")
        page.wait_for_timeout(500)
        print("   after search:", page.inner_text("#resultCount").replace("\n", " "))
        page.click("#resetFilters")
        page.wait_for_timeout(300)
        page.select_option("#filterTheme", "clustering")
        page.wait_for_timeout(300)
        print("   after theme=clustering:", page.inner_text("#resultCount").replace("\n", " "))
        page.click("#resetFilters")
        page.wait_for_timeout(300)

        page.click("#inventoryBody tr:first-child td:nth-child(2)")
        page.wait_for_selector("#questionDrawer:not([hidden])", timeout=10000)
        page.wait_for_timeout(450)
        print("   drawer:", page.inner_text("#drawerTitle"), "->", page.inner_text("#drawerBody")[:100].replace("\n", " | "))
        page.screenshot(path=str(SHOTS / "05-question-detail.png"))
        page.click("#drawerClose")
        page.wait_for_timeout(300)

        scroll_to(page, "#answers")
        page.wait_for_selector("#answersList .answer", timeout=30000)
        page.wait_for_timeout(700)
        print("   answer cards:", page.eval_on_selector_all("#answersList .answer", "els => els.length"),
              "|", page.inner_text("#answerCount").replace("\n", " "))
        page.click("#answersList .answer:first-child .answer-head")
        page.wait_for_timeout(400)
        print("   answers expanded:", page.eval_on_selector_all("#answersList .answer.open", "els => els.length"))
        capture(page, "#answers", SHOTS / "06-answer-library.png")

        scroll_to(page, "#architecture")
        page.wait_for_timeout(1200)
        print("   diagram svg present:", page.eval_on_selector_all("#diagramStage svg", "els => els.length"))
        capture(page, "#architecture", SHOTS / "07-architecture.png")

        page.keyboard.press("Control+k")
        page.wait_for_selector("#paletteBackdrop:not([hidden])", timeout=5000)
        page.fill("#paletteInput", "precision")
        page.wait_for_timeout(700)
        print("   palette results:", page.eval_on_selector_all("#paletteResults .palette-item", "els => els.length"))
        page.screenshot(path=str(SHOTS / "13-command-palette.png"))
        page.keyboard.press("Escape")
        page.wait_for_timeout(300)

        # ---- dark theme capture -------------------------------------
        page.click("#themeToggle")
        page.wait_for_timeout(600)
        print("   theme:", page.get_attribute("html", "data-theme"))
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS / "01-hero.png"))
        capture(page, "#dashboard", SHOTS / "02-dashboard.png")
        capture(page, "#inventory", SHOTS / "03-inventory.png")
        capture(page, "#clusters", SHOTS / "04-duplicate-audit.png")
        capture(page, "#methodology", SHOTS / "08-methodology.png")

        # ---- light theme capture ------------------------------------
        page.click("#themeToggle")
        page.wait_for_timeout(700)
        print("   theme:", page.get_attribute("html", "data-theme"))
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS / "09-overview-light.png"))
        capture(page, "#dashboard", SHOTS / "10-dashboard-light.png")
        capture(page, "#inventory", SHOTS / "14-inventory-light.png")
        capture(page, "#clusters", SHOTS / "15-duplicate-audit-light.png")

        # ---- mobile --------------------------------------------------
        mobile = browser.new_context(viewport={"width": 390, "height": 844},
                                     device_scale_factor=2, is_mobile=True, has_touch=True)
        mpage = mobile.new_page()
        mpage.goto(BASE, wait_until="networkidle", timeout=60000)
        mpage.wait_for_selector("#heroStats .stat-value", timeout=20000)
        mpage.wait_for_timeout(900)
        mpage.screenshot(path=str(SHOTS / "11-mobile-hero.png"))
        scroll_to(mpage, "#inventory")
        mpage.wait_for_timeout(700)
        mpage.screenshot(path=str(SHOTS / "12-mobile-inventory.png"))
        mobile.close()

        browser.close()
    httpd.shutdown()

    print()
    print("console errors :", console_errors if console_errors else "NONE")
    print("failed requests:", failed_requests if failed_requests else "NONE")
    ok = not console_errors and not failed_requests
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(run())
