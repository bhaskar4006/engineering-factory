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
    cmd = [sys.executable, "-B", "-E", "-s", str(ROOT / (tool + ".py")), *map(str, args)]
    result = subprocess.run(cmd, cwd=out, env={"LANG": "C.UTF-8"}, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(tool + " failed. " + result.stderr[-600:].decode(errors="replace"))
    (out / report).write_bytes(result.stdout)
    return result.stdout


def render_lesson(folder, links):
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
    page = (ROOT / "start.html").read_text(encoding="utf8")
    return page.replace("__CASES__", "".join(rows)).replace("__LINKS__", links).replace(
        "__DIFF__", html.escape(read("change.diff").strip()))


def rehearse(out):
    out.mkdir(parents=True, mode=0o700, exist_ok=False)
    command(out, "release", "plan.txt", ROOT / "examples/release.json")
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(command, out, *args) for args in [
            ("parallel", "jobs.json", "demo", "--out", "batch"),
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
    gain = research["holdout"]["median_gain_pct"]
    pages = [
        ("Who calls this package?", "map.html",
         "Trace the greeting change to direct callers and downstream journeys in the system map."),
        ("Did this commit ship?", "delivery/index.html",
         "Pin a push. Compare the PR head with the merge commit and actual deployment target."),
        ("What can run in parallel?", "plan.txt",
         "Three issues in two waves. Check the shared file and the order constraint."),
        ("What did both jobs prove?", "jobs.json",
         "Inspect the status and duration of each job from two isolated copies of the exercise."),
        ("Who needs help with a review?", "queue.html",
         "Filter the queue. Pick an actionable handoff you can unblock."),
        ("Which proposal should survive?", "agent.txt",
         "Trace the four sets of passing examples, including the discarded regression."),
        ("Which schedule looks faster?", "research.txt",
         f"Five strategies tried. The selected schedule reduced modeled time by {gain:.1f}% on synthetic holdouts."),
        ("Can we detect a failure sooner?", "experiment.txt",
         "Reorder serial checks and compare time to the first failure without dropping tests."),
        ("Is this trial ready to expand?", "decision.json",
         f"{decision['decision']} • Look for rescues, abandoned work and uncertainty before changing scope.")]
    links = "".join(f'<a href="{url}"><b>{html.escape(title)}</b><p>{html.escape(note)}</p></a>'
                    for title, url, note in pages)
    page = render_lesson(out / "agent", links)
    (out / "index.html").write_text(page, encoding="utf8")
    return out / "index.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("reports") / ("first-run-" + uuid.uuid4().hex[:8]))
    try:
        print("Open", rehearse(parser.parse_args().out.resolve()))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit("Rehearsal stopped. " + str(exc))
