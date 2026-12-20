"""Optional local Chrome walkthrough of the evaluation dashboard. No generation."""
from pathlib import Path
from playwright.sync_api import sync_playwright

out = Path("docs/screenshots")
out.mkdir(exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome",headless=True)
    page = browser.new_page(viewport={"width":1440,"height":960})
    page.set_default_timeout(150000)
    page.goto("http://127.0.0.1:8501")
    page.get_by_role("button",name="Behind the AI").click()
    page.get_by_text("Travel library",exact=True).wait_for()
    page.get_by_text("AI Performance",exact=True).first.click()
    page.get_by_text("Download results",exact=True).wait_for(timeout=18000)
    page.wait_for_timeout(800)
    for width in (1440,1280,390):
        page.set_viewport_size({"width":width,"height":960})
        page.wait_for_timeout(600)
        for title,file in [("Behind the answer","dashboard"),("Retrieval comparison","ranking"),("Response time","timing"),("Test case explorer","cases")]:
            page.get_by_text(title,exact=True).first.evaluate("e=>e.scrollIntoView({block:'start'})")
            page.wait_for_timeout(400)
            page.screenshot(path=out/f"{file}-{width}.jpg")
            assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth && document.querySelector('.stMain').scrollWidth<=window.innerWidth")
        print(width,"layout OK",flush=True)
    page.set_viewport_size({"width":1280,"height":960})
    page.get_by_label("Search questions").fill("Q25")
    page.get_by_label("Search questions").press("Enter")
    page.get_by_text("Which Vancouver museum displays",exact=False).last.wait_for(timeout=9000)
    page.wait_for_timeout(500)
    for text in ("Evaluation results CSV","Retrieval comparison CSV","Human review worksheet","Evaluation report HTML"):
        with page.expect_download(timeout=8000) as dl:
            page.get_by_text(text,exact=True).last.click(timeout=9000)
        f = dl.value
        actual = f.path().read_bytes()
        original = (Path("evaluation")/f.suggested_filename).read_bytes()
        if f.suggested_filename.endswith(".html"):
            assert b"Phase 9" in actual and original.split(b"<main>")[1] in actual
        else:
            assert actual==original
        print(text,"download OK",flush=True)
    browser.close()
