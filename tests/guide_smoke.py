"""Read-only local walkthrough. Never submit a rating, publish results or call a model."""
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1280,"height":960})
    page.set_default_timeout(18000)
    def click(label):
        page.get_by_text(label,exact=True).first.click()
        page.wait_for_timeout(650)
    page.goto("http://127.0.0.1:8501")
    click("Behind the AI")
    page.get_by_text("Travel library",exact=True).wait_for(timeout=180000)
    click("Review AI Answers")
    page.get_by_label("Local reviewer code",exact=True).fill(Path(".tripshift/reviewer.code").read_text().strip())
    click("Unlock reviews")
    page.get_by_text("AI suggestion",exact=True).wait_for()
    assert not page.get_by_role("radio",name="Supported",exact=True).is_checked()
    assert not page.get_by_role("radio",name="Yes",exact=True).is_checked()
    page.get_by_text("Factual claim",exact=True).evaluate("e=>e.scrollIntoView({block:'start'})")
    page.wait_for_timeout(450)
    page.screenshot(path="docs/screenshots/assisted-review.jpg")
    click("Expected documents")
    click("Next flagged")
    page.get_by_text("Decide whether indoor",exact=False).wait_for()
    click("Answer relevance")
    page.get_by_text("2 / 2",exact=False).first.wait_for()
    with page.expect_download() as dl:
        click("Download review guide")
    assert dl.value.path().read_bytes()==Path("evaluation/assisted_review.html").read_bytes()
    click("Lock reviews")
    page.get_by_label("Local reviewer code",exact=True).wait_for()
    print("All streams, flags, blank decisions, guide download and lock verified")
    browser.close()
