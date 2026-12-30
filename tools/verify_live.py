#!/usr/bin/env python3
"""Verify a deployed URL really loads and behaves like the local application."""
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
errors, failed = [], []

with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
    ctx = b.new_context(viewport={"width": 1440, "height": 950}, device_scale_factor=2)
    pg = ctx.new_page()
    pg.on("console", lambda m: errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    pg.on("requestfailed", lambda r: failed.append(f"{r.url} :: {r.failure}"))

    resp = pg.goto(URL, wait_until="networkidle", timeout=90000)
    print("  HTTP status :", resp.status)
    print("  final url   :", pg.url)
    print("  title       :", pg.title())

    pg.wait_for_selector("#heroStats .stat-value", timeout=45000)
    print("  hero stats  :", pg.eval_on_selector_all("#heroStats .stat-value", "e=>e.map(x=>x.textContent)"))
    print("  kpis        :", pg.eval_on_selector_all("#kpiRow .kpi-value", "e=>e.map(x=>x.textContent)"))
    print("  charts      :", pg.eval_on_selector_all("#themeChart svg,#classChart svg,#clusterChart svg", "e=>e.length"))
    print("  inventory   :", pg.eval_on_selector_all("#inventoryBody tr", "e=>e.length"), "rows |",
          pg.inner_text("#resultCount").replace(chr(10), " "))
    print("  clusters    :", pg.eval_on_selector_all("#clusterGrid .cluster", "e=>e.length"))

    # interaction: search
    pg.fill("#inventorySearch", "reinforcement learning")
    pg.wait_for_timeout(700)
    print("  search      :", pg.inner_text("#resultCount").replace(chr(10), " "))
    pg.click("#resetFilters")
    pg.wait_for_timeout(400)

    # interaction: drawer
    pg.click("#inventoryBody tr:first-child td:nth-child(2)")
    pg.wait_for_selector("#questionDrawer:not([hidden])", timeout=15000)
    pg.wait_for_timeout(500)
    print("  drawer      :", pg.inner_text("#drawerTitle"))
    pg.screenshot(path="/workspace/screenshots/16-live-deployment.png")
    pg.click("#drawerClose")
    pg.wait_for_timeout(300)

    # lazy answers
    pg.evaluate("document.querySelector('#answers').scrollIntoView()")
    pg.wait_for_selector("#answersList .answer", timeout=45000)
    pg.wait_for_timeout(900)
    print("  answers     :", pg.eval_on_selector_all("#answersList .answer", "e=>e.length"), "cards |",
          pg.inner_text("#answerCount").replace(chr(10), " "))

    # diagram
    pg.evaluate("document.querySelector('#architecture').scrollIntoView()")
    pg.wait_for_timeout(1800)
    print("  diagram svg :", pg.eval_on_selector_all("#diagramStage svg", "e=>e.length"))

    # theme toggle
    pg.click("#themeToggle")
    pg.wait_for_timeout(500)
    print("  theme       :", pg.get_attribute("html", "data-theme"))

    b.close()

print("  console errors :", errors if errors else "NONE")
print("  failed requests:", failed if failed else "NONE")
ok = not errors and not failed
print("  RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
