"""Optional running-server test. Only local retrieval and trip follow-ups, no generation."""
from pathlib import Path
import re
from playwright.sync_api import sync_playwright

out = Path("docs/screenshots")
out.mkdir(exist_ok=True)


def check(text):
    page.get_by_text(text, exact=False).first.wait_for(timeout=150000)
    page.wait_for_timeout(500)


def button(text):
    page.get_by_role("button", name=text, exact=True).first.click(timeout=9000)
    page.wait_for_timeout(800)


def click(text):
    page.get_by_text(text,exact=True).last.click(timeout=9000)
    page.wait_for_timeout(800)


def shoot(label, widths=(1440,1280,390)):
    page.wait_for_timeout(600)
    for width in widths:
        page.set_viewport_size({"width":width,"height":940})
        page.wait_for_timeout(450)
        page.evaluate("window.scrollTo(0,0)")
        page.locator('[data-testid="stMain"]').evaluate("(el)=>el.scrollTop=0")
        page.wait_for_timeout(180)
        dims=page.evaluate("""() => {
          const main=document.querySelector('[data-testid="stMain"]');
          return [main.scrollWidth-main.clientWidth,document.body.scrollWidth-innerWidth,main.scrollHeight]
        }""")
        print(label,width,dims,flush=True)
        page.screenshot(path=out/f"{label}-{width}.jpg",quality=83)
    page.set_viewport_size({"width":1440,"height":940})
    page.wait_for_timeout(450)


def walk():
    page.goto("http://127.0.0.1:8501/")
    check("Adventures continue.")
    page.wait_for_timeout(1300)
    shoot("home")
    page.get_by_text("How it works").scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.screenshot(path=out/"steps.jpg")
    button("Sources & limitations")
    check("Photography")
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)
    button("Explore Vancouver →")
    check("Trip overview")
    shoot("vancouver")
    print("icons",page.locator(".weather .tripicon").count(),flush=True)
    click("Revised plan")
    check("Museum of Vancouver")
    click("Original plan")
    page.locator(".st-key-rescueCTA button").click()
    check("Change the weather.")
    shoot("simulation")
    page.locator(".st-key-runRescue button").click()
    check("Your revised plan")
    shoot("rescue")
    for width in (1280,390):
        page.set_viewport_size({"width":width,"height":940})
        page.wait_for_timeout(500)
        page.get_by_text("Day 3 ·",exact=False).last.evaluate("e=>e.scrollIntoView({block:'start'})")
        page.wait_for_timeout(400)
        page.screenshot(path=out/f"timeline-{width}.jpg")
    page.set_viewport_size({"width":1440,"height":940})
    page.get_by_text("Activity costs").scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    page.screenshot(path=out/"costs.jpg")
    with page.expect_download(timeout=9000) as data:
        page.get_by_text("Download revised itinerary").click(timeout=9000)
    assert "Trip readiness" in data.value.path().read_text(encoding="utf-8")
    print("download OK",flush=True)
    click("Live Forecast")
    page.locator(".st-key-runRescue button").click()
    check("Forecast unavailable")
    print("unavailable OK",flush=True)
    click("Simulate a Disruption")
    page.locator(".st-key-runRescue button").click()
    check("Your revised plan")
    page.wait_for_timeout(1000)
    button("Ask TripShift about this plan")
    check("Personalized answers")
    message = page.get_by_placeholder("Ask about your next adventure…")
    message.fill("Which of these attractions are free?",timeout=9000)
    message.press("Enter")
    check("confirmed free")
    click("View supporting sources")
    shoot("chat")
    button("Clear conversation")
    assert page.get_by_text("View supporting sources").count()==0
    button("Behind the AI")
    check("Travel library")
    shoot("library")
    click("Retrieval Explorer")
    click("Explore retrieval")
    check("Final selected evidence")
    shoot("retrieval")
    click("AI Performance")
    check("Previous retrieval check")
    button("Home")
    check("Explore Miami")
    button("Explore Miami →")
    check("Trip overview")
    shoot("miami")
    button("Rescue My Trip")
    check("Change the weather.")
    click("Clear")
    page.locator(".st-key-runRescue button").click()
    check("Your revised plan")
    check("9 stops resolved")
    print(page.locator("body").inner_text()[:650],flush=True)
    page.locator(".st-key-new button").click()
    check("Where are you going?")
    shoot("planner")
    click("Paste a plan")
    page.locator("textarea").first.fill("1 morning Stanley Park\n2 afternoon Science World",timeout=9000)
    page.locator("textarea").first.press("Tab")
    page.wait_for_timeout(800)
    click("Create my trip")
    check("Trip overview")
    shoot("custom",(1280,))
    click("°F")
    print("custom OK",page.locator("body").inner_text()[:640],flush=True)


with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True)
    page=browser.new_page(viewport={"width":1440,"height":940})
    page.set_default_timeout(12000)
    page.on("response",lambda r: print("image",r.status,r.url.split("/")[-1],flush=True) if "/app/static/" in r.url else None)
    try:
        walk()
    except Exception as exc:
        print(type(exc).__name__,str(exc)[:240],page.locator("body").inner_text()[:1050],flush=True)
        page.screenshot(path=out/"inspect.jpg")
        raise
    finally:
        browser.close()
