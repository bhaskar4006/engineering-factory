"""Optional offline browser checks. Run python3 -m benchmarks.worksheet_ui with Playwright and Chromium."""
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

from tools import iterate


def check(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def exercise(browser, width):
    context = browser.new_context(viewport={"width": width, "height": 768}, offline=True, service_workers="block")
    page = context.new_page()
    errors = []
    html = Path(__file__).resolve().parents[1] / "examples/research/worksheet.html"
    url = "http://127.0.0.1:18374/worksheet.html"

    def serve(route):
        # Fulfill just the checked-in document in memory. No web server or file URL required.
        if route.request.url == url:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html.read_bytes())
        else:
            errors.append(route.request.url)
            route.abort()

    context.route("**/*", serve)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)
    page.goto(url)
    for n in range(2, 41):
        page.fill("#budget", str(n))
        check(page.locator("#bar .study").count() == iterate.exploration_minimum(n), f"minimum for {n}")
        check(page.locator("#bar i").count() == n, f"budget for {n}")
    for n in ("-1", "0", "1", "2.5", "41", ""):
        page.fill("#budget", n)
        check(page.locator("#bar i").count() == 0, "invalid budget accepted")
    page.reload()
    page.click("#demo")
    check(page.is_disabled("#freeze") and "3 of 10" in page.inner_text("#groupCount"), "retry counted twice")
    page.fill("#name", "Smaller batches")
    page.fill("#measure", "215")
    page.select_option("#passed", "pass")
    page.click("#add")
    page.click("#freeze")
    check("Smaller batches" in page.inner_text("#chosen"), "selected failed option")
    page.fill("#freshBase", "310")
    page.fill("#freshOption", "221")
    page.select_option("#freshPass", "pass")
    page.click("#confirm button")
    check("Ready for human review" in page.inner_text("#status"), "fresh check")
    check(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "page overflow")
    page.reload()
    check(page.input_value("#note") == "", "retained note")
    for key, value in {"metric": "Tasks per hour", "guard": "Preserve order", "budget": 2,
                       "baseline": 100, "target": 120}.items():
        page.fill("#" + key, str(value))
    page.click("#setupForm button")
    page.fill("#name", "Batch")
    page.fill("#measure", "120")
    page.select_option("#passed", "pass")
    page.click("#add")
    check(page.is_enabled("#freeze"), "higher target should be eligible")
    page.select_option("#type", "0")
    page.fill("#measure", "80")
    page.select_option("#passed", "fail")
    page.click("#freeze")
    check(page.is_hidden("#confirm") and page.input_value("#measure") == "80", "unrecorded retry discarded")
    page.click("#add")
    check(page.is_disabled("#freeze") and "80" in page.input_value("#note"), "failed retry ignored")
    check(not errors, str(errors))
    context.close()


if __name__ == "__main__":
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            for width in (320, 1280):
                exercise(browser, width)
                print(f"{width}px passed all budgets, sample, fresh result and failed retry")
        finally:
            browser.close()
