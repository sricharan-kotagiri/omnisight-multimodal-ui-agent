"""Walk the mock shop and store desktop and mobile snapshots."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import sync_playwright

DESKTOP = {"width": 1280, "height": 800}
MOBILE = {"width": 390, "height": 844}
_VIEWPORTS = (("desktop", DESKTOP), ("mobile", MOBILE))


def navigate_shop(capture_dir: Path, shop_dir: Path) -> dict[str, str]:
    """Click catalog, cart, then checkout at both viewports.

    Returns artifact names relative to capture_dir.
    """
    capture_dir.mkdir(parents=True, exist_ok=True)
    index = (shop_dir / "index.html").resolve().as_uri()
    saved: dict[str, str] = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        try:
            for name, viewport in _VIEWPORTS:
                page.set_viewport_size(viewport)
                page.goto(index)
                _save_state(page, capture_dir, name, "catalog", saved)
                page.get_by_role("link", name="View cart").click()
                page.wait_for_load_state("load")
                _save_state(page, capture_dir, name, "cart", saved)
                page.get_by_role("link", name="Checkout").click()
                page.wait_for_load_state("load")
                _save_state(page, capture_dir, name, "checkout", saved)
        finally:
            browser.close()
    return saved


def capture_checkout(shop_dir: Path, dest: Path) -> None:
    """Reload the copied checkout at the mobile viewport."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    target = (shop_dir / "checkout.html").resolve().as_uri()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport=MOBILE)
        try:
            page.goto(target)
            page.screenshot(path=str(dest), full_page=True)
        finally:
            browser.close()


def _save_state(page, capture_dir: Path, viewport: str, state: str, saved: dict) -> None:
    stem = f"{viewport}-{state}"
    screenshot = capture_dir / f"{stem}.png"
    html_path = capture_dir / f"{stem}.html"
    page.screenshot(path=str(screenshot), full_page=True)
    html_path.write_text(page.content(), encoding="utf-8")
    saved[f"{stem}_png"] = screenshot.name
    saved[f"{stem}_html"] = html_path.name
