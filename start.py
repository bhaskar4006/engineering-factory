"""Run a local factory rehearsal without credentials, network access or external writes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import html
import json
from pathlib import Path
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parent


def command(out, tool, report, *args):
    cmd = [sys.executable, "-B", "-E", "-s", str(ROOT / "tools" / (tool + ".py")), *map(str, args)]
    result = subprocess.run(cmd, cwd=out, env={"LANG": "C.UTF-8"}, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(tool + " failed. " + result.stderr[-600:].decode(errors="replace"))
    (out / report).write_bytes(result.stdout)
    return result.stdout


def render_lesson(folder, links, featured=""):
    def read(name):
        return (folder / name).read_text(encoding="utf8")
    cases = json.loads(read("design.json"))["cases"]
    trials = [json.loads(line) for line in read("trials.jsonl").splitlines()]
    checks = json.loads(read("evidence.json"))["checks"]
    # Refuse to show this specific worked explanation after a changed example or result.
    if ([t["verdict"] for t in trials] != ["baseline", "keep", "discard", "keep"]
            or [t["passed"] for t in trials] != [[0, 3], [0, 1, 3], [0, 1, 2], [0, 1, 2, 3]]
            or [case["args"] for case in cases] != [["Ada"], [""], ["  "], [" Ada "]]
            or [r["exit"] for r in checks] != [0, 1, 0, 0]):
        raise RuntimeError("Greeting rehearsal changed. Recheck the worked explanation.")
    rows = []
    for i, case in enumerate(cases):
        raw = case["args"][0]
        label = html.escape(json.dumps(raw).replace(" ", "·"))
        cells = "".join('<td><span class="pill">Pass</span></td>' if i in t["passed"]
                        else '<td><span class="pill miss">Fail</span></td>' for t in trials)
        rows.append(f'<tr><th scope="row"><code class="codecase">{label}</code></th>{cells}</tr>')
    page = (ROOT / "tools" / "templates" / "start.html").read_text(encoding="utf8")
    return (page.replace("__CASES__", "".join(rows)).replace("__LINKS__", links)
            .replace("__FEATURED__", featured).replace("__DIFF__", html.escape(read("change.diff").strip())))


def cards(pages):
    return "".join(f'<a href="{url}"><b>{html.escape(title)}</b><p>{html.escape(note)}</p></a>'
                   for title, url, note in pages)


def next_steps(research, delivery):
    """Explain the two separate exercises only when the underlying results match."""
    reviewed = [item for item in delivery["changes"] if item["number"] == 218]
    if (delivery["mode"] != "demo" or delivery["target"] != "production"
            or len(reviewed) != 1 or reviewed[0]["status"] != "Deployed"
            or reviewed[0]["sha"] == reviewed[0]["release"] or not research["demo"]
            or research["decision"] != "DISCUSS" or research["holdout"]["median_gain_pct"] <= 0):
        raise RuntimeError("Example results changed. Recheck the release and scheduling exercises.")
    later = research["holdout"]
    return cards([
        ("Follow a change to production", "delivery/index.html",
         "Search for #218. Compare the original commit with the one deployed after the merge."),
        ("Improve the next build", "research.txt",
         f"Tried {len(research['trials'])} test schedules. On {later['builds']} new simulated builds, the median "
         f"time saved was {later['median_gain_pct']:.1f}%. Verify on a real build first.")])


def rehearse(out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    command(out, "release", "plan.txt", ROOT / "examples/release.json")
    # This demo already launches two workers and their own test processes.
    # Keep its peak separate from the other exercises on small machines.
    command(out, "parallel", "jobs.json", "demo", "--out", "batch")
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(command, out, *args) for args in [
            ("research", "research.txt", "demo"),
            ("agent", "agent.txt", "demo", "--out", "agent"),
            ("lab", "experiment.txt", "demo")]]
        for job in jobs:
            job.result()
    command(out, "pipeline", "pipeline.txt", "--demo", "--out", "delivery")
    command(out, "dashboard", "queue.txt", "--demo", "--output", "queue.html")
    command(out, "architecture", "map.txt", "--demo", "--output", "map.html")
    decision = json.loads(command(out, "readiness", "decision.json", ROOT / "examples/trials.csv"))
    runs = json.loads((out / "jobs.json").read_text())["tasks"]
    research = json.loads(next((out / "reports").glob("research-*.json")).read_text())
    if len(runs) != 2 or any(job["status"] != "passed" for job in runs):
        raise RuntimeError("Incomplete demonstration")
    delivery = json.loads((out / "delivery/state.json").read_text())
    pages = [
        ("Who calls this package?", "map.html",
         "Trace the greeting change to direct callers and downstream journeys in the system map."),
        ("Can a coupon apply twice?", "coupon.html",
         "Compare two orders of the same requests. Check that a valid coupon still works."),
        ("What can run in parallel?", "plan.txt",
         "Three issues in two waves. Check the shared file and the order constraint."),
        ("What did both jobs prove?", "jobs.json",
         "Inspect the status and duration of each job from two isolated copies of the exercise."),
        ("Who needs help with a review?", "queue.html",
         "Filter the queue. Pick an actionable handoff you can unblock."),
        ("Which proposal should survive?", "agent.txt",
         "Trace the four sets of passing examples, including the discarded regression."),
        ("Can we detect a failure sooner?", "experiment.txt",
         "Reorder serial checks and compare time to the first failure without dropping tests."),
        ("Is this trial ready to expand?", "decision.json",
         f"{decision['decision']} • Look for rescues, abandoned work and uncertainty before changing scope.")]
    # A fixed, separate replay. Never run 40 candidate searches just to open the tour.
    prompt = ROOT / "examples/sessions/index.html"
    (out / "goal.html").write_bytes(prompt.read_bytes())
    contract = ROOT / "examples/contracts/index.html"
    (out / "coupon.html").write_bytes(contract.read_bytes())
    replay = ROOT / "examples/iterations/report.html"
    (out / "stopping.html").write_bytes(replay.read_bytes())
    worksheet = ROOT / "examples/research/worksheet.html"
    (out / "worksheet.html").write_bytes(worksheet.read_bytes())
    page = render_lesson(out / "agent", cards(pages), next_steps(research, delivery))
    (out / "index.html").write_text(page, encoding="utf8")
    return out / "index.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("reports") / ("first-run-" + uuid.uuid4().hex[:8]))
    try:
        print("Open", rehearse(parser.parse_args().out.resolve()))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit("Rehearsal stopped. " + str(exc))
