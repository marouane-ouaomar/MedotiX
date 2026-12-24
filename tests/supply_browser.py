"""Verify the map to supply order workflow in a seeded local emulator."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def login(browser, name):
    p = browser.new_page()
    p.set_default_timeout(15000)
    p.on("dialog", lambda dlg: dlg.accept())
    p.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
    p.goto("http://127.0.0.1:8076", wait_until="networkidle")
    p.locator("header button").first.click()
    for field in ("email", "password"):
        p.fill(f"[name={field}]", accounts[name][field])
    p.locator("#login button").click()
    p.wait_for_selector(".desk h1")
    return p


def state(p, value):
    expect(p.locator(".order .state").first).to_have_text(value, timeout=15000)


accounts = json.loads(Path(".local/accounts.json").read_text())
with sync_playwright() as driver:
    browser = driver.chromium.launch(channel="chrome", headless=True)
    staff = login(browser, "woodhull")
    staff.click("nav [data-view=map]")
    staff.click("#private [data-pin=D]")
    expect(staff.locator("#private .route.lit")).to_have_count(16)
    staff.click("#deskD [data-pick=D]")
    staff.fill("#order [name=amount]", "3")
    staff.click("#order button")
    state(staff, "Pending")
    supplier = login(browser, "depot")
    supplier.click("nav [data-view=orders]")
    state(supplier, "Pending")
    supplier.click("[data-command=authorize]")
    state(supplier, "Approved")
    supplier.click("[data-command=ship]")
    state(supplier, "Dispatched")
    staff.click("#refresh")
    state(staff, "Dispatched")
    staff.click("[data-command=deliver]")
    state(staff, "Received")
    staff.set_viewport_size(dict(width=375, height=812))
    assert staff.evaluate("document.documentElement.scrollWidth<=innerWidth")
    for name in ("bay", "blood"):
        other = login(browser, name)
        other.click("nav [data-view=orders]")
        expect(other.locator(".order-empty")).to_be_visible()
    browser.close()
    print("Hospital, depot and unrelated staff views passed")
