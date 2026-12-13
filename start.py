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
    command(out, "portfolio", "programs.txt", "--demo", "--batch", "batch/summary.json",
            "--output", "programs.html")
    command(out, "dashboard", "queue.txt", "--demo", "--output", "queue.html")
    decision = json.loads(command(out, "readiness", "decision.json", ROOT / "examples/trials.csv"))
    runs = json.loads((out / "jobs.json").read_text())["tasks"]
    research = json.loads(next((out / "reports").glob("research-*.json")).read_text())
    if len(runs) != 2 or any(job["status"] != "passed" for job in runs):
        raise RuntimeError("Incomplete demonstration")
    gain = research["holdout"]["median_gain_pct"]
    pages = [
        ("01", "Program review", "programs.html", "Inspect the flagged outcomes. Move benefit realization to zero in Value."),
        ("02", "Review queue", "queue.html", "Filter the worklist. Choose the oldest review you can unblock."),
        ("03", "Release plan", "plan.txt", "Three issues in two waves. Find the shared file and its ordering constraint."),
        ("04", "Build evidence", "batch/greet-blank/evidence.json",
         "Two copies of one fixture passed real checks. The patch and review verdicts are scripted."),
        ("05", "Agent trials", "agent.txt",
         "See the baseline, a partial gain, a discarded regression and the final repair."),
        ("06", "Research result", "research.txt",
         f"Five strategies tried. The selected schedule reduced modeled time by {gain:.1f}% on synthetic holdouts."),
        ("07", "Team experiment", "experiment.txt", "Two teams saved similar time. See why only one should keep exploring."),
        ("08", "Autonomy review", "decision.json",
         f"{decision['decision']} • Look for abandoned work, rescues and uncertainty before expanding scope.")]
    links = "".join(f'<a href="{url}"><span>{n}</span><div><b>{title}</b><p>{html.escape(note)}</p></div></a>'
                    for n, title, url, note in pages)
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Engineering Factory · Rehearsal</title>
<style>
body{background:#f4f6f6;color:#132d35;font:16px/1.5 system-ui;margin:0}
main{max-width:800px;margin:auto;padding:36px 5vw}
small,span{color:#087064;font-weight:700;letter-spacing:.06em}
h1{font-size:clamp(28px,5vw,44px);letter-spacing:-.04em;margin:8px 0}
p{color:#485e68;margin:3px 0}a{background:white;border:1px solid #d7e2e2;display:flex;
padding:19px 22px;margin:12px 0;border-radius:12px;color:inherit;text-decoration:none;gap:20px}
a:hover{border-color:#087064}b{font-size:18px}nav{margin-top:25px}
</style><main><small>ENGINEERING FACTORY / OFFLINE REHEARSAL</small>
<h1>From a release plan to a decision</h1>
<p>These separate exercises use synthetic data. The batch and program register share IDs. The release preview and queue are independent scenarios. No GitHub writes or paid calls. Open each result to inspect the evidence.</p>
<nav>""" + links + "</nav></main></html>"
    (out / "index.html").write_text(page, encoding="utf8")
    return out / "index.html"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("reports") / ("first-run-" + uuid.uuid4().hex[:8]))
    try:
        print("Open", rehearse(parser.parse_args().out.resolve()))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit("Rehearsal stopped. " + str(exc))
