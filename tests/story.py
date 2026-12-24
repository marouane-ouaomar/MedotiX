"""Real browser demonstration against a fresh local seed."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

accounts = json.loads(Path(".local/accounts.json").read_text())


def click(page, selector):
    with page.expect_response(lambda r: "/workspace?" in r.url) as response:
        page.locator(selector).first.click()
    assert response.value.status == 200
    expect(page.locator("#notice")).not_to_have_text("Working…")
    page.wait_for_timeout(150)


def signin(browser, name):
    page = browser.new_page()
    page.set_default_timeout(10000)
    page.on("dialog", lambda dlg: dlg.accept())
    page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
    page.goto("http://127.0.0.1:8076")
    page.wait_for_load_state("networkidle")
    page.locator("header button").first.click()
    for field in ("email", "password"):
        page.fill(f"[name={field}]", accounts[name][field])
    click(page, "#login button")
    return page


def select(page, key):
    page.fill("#filter input", key)
    click(page, "#filter button")
    expect(page.locator(".list details[data-case]")).to_have_count(1)


with sync_playwright() as engine:
    browser = engine.chromium.launch(channel="chrome", headless=True)
    patient = signin(browser, "patient")
    patient.locator("#request summary").click()
    patient.select_option("[name=service]", "Day care")
    click(patient, "#preferences button")
    key = patient.locator("details[data-case]").first.get_attribute("data-case")
    atlas = signin(browser, "atlas")
    select(atlas, key)
    click(atlas, "[data-command=review]")
    tower = signin(browser, "tower")
    click(tower, "[data-command=plan]")
    click(tower, "nav [data-view=map]")
    expect(tower.locator("#private .graph")).to_be_visible()
    bay = signin(browser, "bay")
    select(bay, "MR001")
    click(bay, "[data-command=approve]")
    supply = signin(browser, "depot")
    select(supply, "MR001")
    click(supply, "[data-command=approve]")
    select(patient, "MR001")
    click(patient, "[data-command=accept]")
    expect(patient.locator(".list")).to_contain_text("Confirmed")
    click(tower, "[data-view=simulate]")
    click(tower, "#scenario button")
    expect(tower.locator(".desk .grid")).to_contain_text("64 of 69")
    with tower.expect_download() as file:
        tower.locator("[data-file=json]").click()
    result = json.loads(file.value.path().read_text())
    assert result["results"][1]["served"] == 64
    tower.select_option("[name=disruption]", "Both")
    click(tower, "#scenario button")
    expect(tower.locator(".desk .grid")).to_contain_text("No feasible routes")
    click(tower, "[data-view=inventory]")
    expect(tower.locator(".desk article").first).to_contain_text("2 reserved")
    tower.locator("#logout").click()
    expect(tower.locator("#public")).to_be_visible()
    browser.close()
    print("Browser story passed")
