"""Check mobile registration and delivery to the local reset queue without exposing its codes."""

from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as engine:
    browser = engine.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
    page.goto("http://127.0.0.1:8076")
    page.wait_for_load_state("networkidle")
    email = uuid4().hex + "@example.test"
    page.locator("header button").first.click()
    page.locator('#access [data-login="Create patient account"]').click()
    page.fill("[name=email]", email)
    page.fill("[name=password]", uuid4().hex)
    page.locator("#login button").press("Enter")
    expect(page.locator(".desk h1")).to_have_text("My appointments", timeout=15000)
    page.locator("#menu").press("Enter")
    page.locator("#logout").press("Enter")
    page.locator("header button").first.press("Enter")
    page.locator("[data-login='Reset password']").press("Enter")
    page.fill("[name=email]", email)
    page.locator("#login button").press("Enter")
    expect(page.locator("dialog [role=alert]")).to_contain_text("Check your inbox")
    result = page.request.get(
        "http://127.0.0.1:9099/emulator/v1/projects/demo-medotix/oobCodes"
    ).json()
    assert any(
        entry["email"] == email and entry["requestType"] == "PASSWORD_RESET"
        for entry in result["oobCodes"]
    )
    browser.close()
    print("Mobile registration and reset queue passed")
