"""Exercise the world view without requesting any community tiles."""

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as engine:
    browser = engine.chromium.launch(channel="chrome", headless=True)
    for width, height in [(1366, 820), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(9000)
        page.goto("http://127.0.0.1:8076/", wait_until="networkidle")
        print("Map", width, errors, flush=True)
        expect(page.locator(".route")).to_have_count(31)
        expect(page.locator(".pin")).to_have_count(18)
        expect(page.locator(".pin:visible")).to_have_count(18)
        expect(page.locator(".leaflet-land-pane path").first).to_be_visible()
        page.screenshot(path=f".local/nyc{width}.png")
        for _ in range(12):
            page.click("[data-zoom=out]")
        expect(page.locator(".cluster")).to_be_visible()
        assert int(page.locator(".leaflet-land-pane path").count()) >= 170
        page.screenshot(path=f".local/world{width}.png")
        page.click("[data-zoom=fit]")
        expect(page.locator(".pin:visible")).to_have_count(18)
        page.click("[data-key=F] .placeBtn")
        page.click("#pubF [data-related=D]")
        expect(page.locator(".trip")).to_contain_text("4.63 km")
        page.click(".trip")
        page.select_option("#pubF .compare", "P")
        expect(page.locator(".trip")).to_contain_text("Staten Island")
        page.screenshot(path=f".local/trip{width}.png")
        page.select_option(".systems", "NYC Health + Hospitals")
        expect(page.locator(".place:visible")).to_have_count(11)
        page.select_option(".systems", "Northwell Health")
        expect(page.locator(".place:visible")).to_have_count(3)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        page.close()
    browser.close()
    print("Map zoom, filters, directed routes and local fallback passed")
