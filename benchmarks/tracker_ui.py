"""Optional, offline Chromium check for pins across status changes and retention.

Requires Playwright and Chromium. The ordinary Python suite does not import this module.
"""
from copy import deepcopy
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import pipeline  # noqa: E402


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def exercise(browser, path, width):
    snapshot = pipeline.demo()
    selected = snapshot["changes"][0]
    # A repeated push with an identical subject and SHA stays in the original filter.
    sibling = deepcopy(selected)
    sibling.update(event_id="9000", key=selected["sha"] + "-" + "a" * 12)
    snapshot["changes"].insert(1, sibling)
    path.write_text(pipeline.render(snapshot), encoding="utf8")
    # Provide only the synthetic page in memory. No server, remote navigation or file URL.
    root = "http://127.0.0.1:18374/tracker.html"
    context = browser.new_context(viewport={"width": width, "height": 900}, offline=True)
    def serve(route):
        if route.request.url.partition("#")[0] == root:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=path.read_text(encoding="utf8"))
        else:
            route.abort()

    context.route("**/*", serve)
    errors = []
    context.on("request", lambda req: errors.append("Unexpected request") if not req.url.startswith(root) else None)
    tab = context.new_page()
    tab.set_default_timeout(5000)
    tab.on("pageerror", lambda error: errors.append(str(error)))
    tab.goto(root)
    tab.locator("#filter").select_option("Needs attention")
    tab.locator(".lane").filter(has_text="Push 8106").click()
    tab.wait_for_url(root + "#" + selected["key"])
    with context.expect_page(timeout=5000) as new:
        tab.get_by_text("Open in separate tab").click()
    child = new.value
    child.wait_for_load_state()
    root_detail = tab.locator("#detail")
    separate = child.locator("#detail")
    require("Push 8106" in separate.inner_text(), "New tab lost its selected push")
    # Emulate the filter state saved by the polling timer. Only the group changes in this UI fixture.
    tab.evaluate("history.replaceState({filter:'Needs attention',q:''},'')")
    check, = [r for r in selected["evidence"]["runs"] if r["state"] == "failure"]
    check.update(state="running", attempt=2, time=snapshot["updated"])
    selected["status"], selected["next"] = pipeline.summarize(selected, snapshot["target"])
    require(selected["status"] == "Running", "Retry fixture did not enter the expected group")
    path.write_text(pipeline.render(snapshot), encoding="utf8")
    tab.reload()
    require("Push 8106" in root_detail.inner_text() and "Push 9000" not in root_detail.inner_text(),
            "A status change substituted the sibling for the pinned push")
    require("Push 9000" in tab.locator("#list").inner_text(), "The remaining result should still be listed")
    require("outside the current filters" in root_detail.inner_text(), "Missing filter warning")
    require(tab.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Page overflow")
    tab.get_by_role("button", name="Show in list").click()
    require("Push 8106" in tab.locator('.lane[aria-current="true"]').inner_text(), "Pin lost on reveal")
    tab.locator("#query").fill("Push 9000")
    require("Push 9000" in root_detail.inner_text(), "Push search failed")
    require(not tab.evaluate("location.hash") and "9000" not in tab.url, "Stale pin or exposed query")
    child.reload()
    require("Push 8106" in separate.inner_text(), "Searching in another tab changed this tab")
    snapshot["changes"].pop(0)
    path.write_text(pipeline.render(snapshot), encoding="utf8")
    child.reload()
    require("absent from this snapshot" in separate.inner_text(), "An expired pin needs a warning")
    require("Push 9000" not in separate.inner_text(), "Expired pin fell through to a sibling")
    child.get_by_role("button", name="Show latest").click()
    require("Push 9000" in separate.inner_text(), "Returning to the latest push failed")
    tab.locator("#query").fill("")
    tab.locator(".lane").filter(has_text="Push 8102").click()
    tab.get_by_text("A different revision reached this target.", exact=False).click()
    require("no verified link" in root_detail.inner_text(), "Unrelated delivery should not be credited")
    tab.locator(".lane").filter(has_text="Push 8103").click()
    root_detail.get_by_text("Target success recorded", exact=False).wait_for()
    require("Target success recorded 2026-12-10 15:33 UTC" in root_detail.inner_text(),
            "The observation clock must not replace a deployment time")
    denied = next(x for x in snapshot["changes"] if x["event_id"] == "8103")
    require("Synthetic example" in root_detail.inner_text(), "Missing demo source")
    snapshot["mode"] = "github"
    denied["evidence"]["runs"][0]["origin"] = "Receipt"
    path.write_text(pipeline.render(snapshot), encoding="utf8")
    tab.reload()
    require("GITHUB + RECEIPTS" in tab.locator("#mode").inner_text(), "Missing receipt disclosure")
    require("GitHub deployment" in root_detail.inner_text(), "An imported check changed the target label")
    rollout = next(d for d in denied["evidence"]["deployments"] if d["name"] == snapshot["target"])
    rollout["origin"] = "Receipt"
    path.write_text(pipeline.render(snapshot), encoding="utf8")
    tab.reload()
    require("Exported receipt" in root_detail.inner_text() and "Receipt · attempt" in root_detail.inner_text(),
            "An imported deployment was presented as a GitHub deployment")
    require(tab.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Receipt label overflow")
    denied["evidence"]["deployments"] = []
    denied["evidence"]["errors"] = [
        "GitHub denied access (403). Check Deployments read access for this repository."]
    denied["status"], denied["next"] = pipeline.summarize(denied, snapshot["target"])
    path.write_text(pipeline.render(snapshot), encoding="utf8")
    tab.reload()
    text = root_detail.inner_text()
    require("Deployments read access" in text and "Unverified" in text
            and "No environment has reported" not in text and "Target success recorded" not in text,
            "A denied read must leave the rollout unverified")
    require(tab.evaluate("document.documentElement.scrollWidth<=innerWidth"), "Warning overflow")
    require(not errors, "Page or network errors")
    context.close()


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=shutil.which("chromium"))
        for w in (320, 375, 800, 1440):
            exercise(browser, Path(tmp).resolve() / "tracker.html", w)
            print(f"Passed push selection and retention at {w}px")
        browser.close()


if __name__ == "__main__":
    main()
