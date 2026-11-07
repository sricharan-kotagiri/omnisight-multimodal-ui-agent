from playwright.sync_api import Page, expect


def test_example_website_title(page: Page):
    page.goto("https://example.com")
    expect(page).to_have_title("Example Domain")


def test_example_website_body_content(page: Page):
    page.goto("https://example.com")
    body = page.locator("body")
    expect(body).to_be_visible()
    expect(body).to_contain_text("documentation examples")


def test_example_website_has_description(page: Page):
    page.goto("https://example.com")
    description = page.locator("p")
    expect(description.first).to_be_visible()
    expect(description.first).not_to_be_empty()


def test_example_website_link(page: Page):
    page.goto("https://example.com")
    link = page.get_by_role("link", name="Learn more")
    expect(link).to_be_visible()
    expect(link).to_have_attribute("href", "https://iana.org/help/example-domains")
