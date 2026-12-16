"""Optional end-to-end smoke against the running synthetic demo."""

import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 1440, "height": 1024})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:5173")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def visible(name):
        expect(page.get_by_text(name, exact=True).first).to_be_visible()

    visible("Synthetic data")
    visible("19,531")
    expect(page.locator(".recharts-area-curve")).to_be_visible()
    if os.getenv("SAVE_SCREENSHOT"):
        page.screenshot(path="docs/overview.png", full_page=True)
    page.get_by_label("Product", exact=True).select_option("Cards")
    visible("100%")
    page.get_by_label("Issue", exact=True).select_option("Billing dispute")
    visible("4,503")
    click("Reset filters")
    visible("19,531")
    click("Complaint explorer")
    click("Next")
    page.get_by_label("Search groups").fill("unlisted")
    visible("No matching groups")
    click("Product & issue trends")
    visible("Monthly detail")
    click("Forecasting")
    visible("Three-month outlook")
    visible("50.7")
    click("Data quality")
    visible("19,534")
    click("Executive overview")
    page.route("**/api/v1/overview?*", lambda route: route.fulfill(status=503))
    page.get_by_label("Product", exact=True).select_option("Deposits")
    visible("Retry")
    page.unroute("**/api/v1/overview?*")
    click("Retry")
    visible("100%")
    page.set_viewport_size({"width": 390, "height": 840})
    page.wait_for_timeout(350)
    assert page.evaluate("document.body.scrollWidth<=window.innerWidth")
    assert not errors, errors
    browser.close()
    print("Dashboard smoke passed")
