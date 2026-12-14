"""Probe the role of human context in a synthetic review. No real evidence, models or approvals."""
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import review
import factory

CASES = ROOT / "benchmarks/review-contexts.tsv"
CASES_SHA = "da4d3ec4e92823d77d40f270a7c8858e2c5af842820baa2a610e89be09196896"


def contexts(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CASES_SHA:
        raise ValueError("Changed challenge set. Check the fixture before comparing results.")
    return list(csv.DictReader(io.StringIO(raw.decode("utf8")), delimiter="\t"))


def exercise(row, view, answer=None):
    """Vary labels only. The synthetic local program is never run or sent anywhere."""
    name = row["code_label"] if view != "goal" else "greet"
    design = review.read(ROOT / "examples/design.json") | {"entrypoint": "src.greeter." + name}
    if view != "identifier":
        design["goal"] = row["english"]
    policy = review.make_policy(ROOT / "pilot.json", design, True)
    review.check_policy(policy, design)
    original = {factory.SAMPLE: (ROOT / factory.SAMPLE).read_text().replace("def greet(", "def " + name + "(")}
    changes = {factory.SAMPLE: factory.FIX.replace("def greet(", "def " + name + "(")}
    factory.validate(policy, {"files": original}, changes)
    answers = review.read(ROOT / "examples/review/answers.json")
    if answer:
        answers["risk"] = answer
    binding = dict(policy_sha256=factory.digest(policy), run_sha256=factory.digest(["synthetic", changes]),
                   preserved_cases=[0, 3])
    material = policy, design, original, changes, binding
    assessment = review.template(binding) | {"answers": answers}
    result = review.route(material, assessment, binding["policy_sha256"], binding["run_sha256"])
    if result["human_decision_required"] is not True:
        raise ValueError("Unexpected authority. Check the implementation.")
    return result["decision"]


def run():
    rows = contexts(CASES)
    trials = {}
    for view in ("goal", "identifier", "both"):
        trials[view] = {group: dict(Counter(exercise(row, view) for row in rows if row["expected"] == group))
                        for group in ("routine", "peer", "unknown")}
    controls = {}
    for group, answer in (("peer", "sensitive"), ("unknown", "unknown")):
        controls[group] = dict(Counter(exercise(row, "both", answer) for row in rows if row["expected"] == group))
    return dict(synthetic=True, contexts=len(rows), views=trials, human_declaration=controls,
                limit="A repeated fixture tests routing cues only. It cannot measure operational safety.")


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
