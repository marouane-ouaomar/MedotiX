"""Exercise the real SDK using private, generated local accounts only."""

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

accounts = json.loads(Path(".local/accounts.json").read_text())
with sync_playwright() as driver:
    browser = driver.chromium.launch(channel="chrome", headless=True)
    for role in ("tower", "patient", "bay", "depot"):
        page = browser.new_page(viewport=dict(width=1440, height=900))
        page.set_default_timeout(15000)
        page.on("pageerror", lambda err: print(err.name))
        page.on(
            "response",
            lambda r: print(r.status, r.url.split("?")[0]) if r.status >= 400 else None,
        )
        page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
        page.goto("http://127.0.0.1:8076")
        page.wait_for_load_state("networkidle")
        if role == "tower":
            page.screenshot(path="docs/landing.png")
        page.locator("header button").first.click()
        page.fill("[name=email]", accounts[role]["email"])
        page.fill("[name=password]", accounts[role]["password"])
        page.locator("#login button").press("Enter")
        page.wait_for_selector(".desk")
        for w, h in [(1920, 1080), (1366, 768), (820, 1050), (390, 844)]:
            page.set_viewport_size(dict(width=w, height=h))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (
                role,
                w,
            )
            if w == 1366 and role == "tower" or w == 390 and role == "patient":
                page.screenshot(path=f"docs/{role}.png")
        print(role, "OK", flush=True)
        page.close()
    browser.close()
