from playwright.sync_api import sync_playwright

from ai_self_healing.pipeline import DEMO_SHOP


def _intersects(first: dict, second: dict) -> bool:
    return not (
        first["x"] + first["width"] <= second["x"]
        or second["x"] + second["width"] <= first["x"]
        or first["y"] + first["height"] <= second["y"]
        or second["y"] + second["height"] <= first["y"]
    )


def test_mobile_checkout_clips_the_submit_button_and_overlaps_the_total():
    checkout = (DEMO_SHOP / "checkout.html").resolve().as_uri()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(checkout)
            button = page.locator("#place-order").bounding_box()
            label = page.locator(".price-label").bounding_box()
            price = page.locator(".price-value").bounding_box()
            assert button is not None and label is not None and price is not None
            assert button["x"] + button["width"] > 390
            assert _intersects(label, price)

            page.set_viewport_size({"width": 1280, "height": 800})
            page.goto(checkout)
            button = page.locator("#place-order").bounding_box()
            label = page.locator(".price-label").bounding_box()
            price = page.locator(".price-value").bounding_box()
            assert button is not None and label is not None and price is not None
            assert 0 <= button["x"]
            assert button["x"] + button["width"] <= 1280
            assert not _intersects(label, price)
        finally:
            browser.close()
