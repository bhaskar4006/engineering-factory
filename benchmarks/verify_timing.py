"""Replay the factory verification study. Reads recorded metadata only."""
from datetime import UTC, datetime
from itertools import permutations
import json
import math
from pathlib import Path
import random
from statistics import median
import sys
from tempfile import TemporaryDirectory

DATA = Path(__file__).resolve().parent / "verification"
if __name__ == "__main__":
    sys.path.insert(0, str(DATA.parents[1]))

from tools import research


def require(value):
    if not value:
        raise ValueError("Check timings, order, coverage and recorded method")


def load(name):
    rows = [json.loads(line) for line in (DATA / (name + ".jsonl")).read_text(encoding="utf8").splitlines()]
    stamps = [datetime.fromisoformat(r["observed"]) for r in rows]
    require(all(t.tzinfo == UTC for t in stamps) and stamps == sorted(set(stamps)))
    return rows


def orders(pairs=None):
    """Recreate the declared schedules. All trials use a separate seeded stream."""
    gen = random.Random(46357 if pairs is None else 652901)
    for _ in range(7 if pairs is None else pairs // 4):
        block = list(permutations("SCR")) if pairs is None else ["SP", "SP", "PS", "PS"]
        gen.shuffle(block)
        yield from map("".join, block)


def profiles(rows):
    cal = rows[0]
    require(len(rows) == 21 and cal["tests"] == 432)
    tests = list(cal["by_module"])
    require(tests == sorted(tests))
    cases = []
    for i, r in enumerate(rows):
        require(r["index"] == i and r["digest"] == cal["digest"] and r["tests"] == cal["tests"])
        require(list(r["by_module"]) == tests)
        cases.append(dict(workers=2, estimate_ms=list(cal["by_module"].values()),
                          baseline=[j % 2 for j in range(len(tests))], actual_ms=list(r["by_module"].values())))
    with TemporaryDirectory() as root:
        a, b = Path(root) / "train.json", Path(root) / "holdout.json"
        a.write_text(json.dumps(cases[1:11]), encoding="utf8")
        b.write_text(json.dumps(cases[11:]), encoding="utf8")
        result = research.search(a, b, target=10)
    require(result["decision"] == "DISCUSS")
    return result


def check(rows, ntests, pairs=None, calibration=None, selected=None):
    expected = [(i, seq, mode) for i, seq in enumerate(orders(pairs), 1) for mode in seq]
    require(type(ntests) is int and ntests > 0 and len(rows) == len(expected))
    for r, key in zip(rows, expected, strict=True):
        require((r["block"], r["order"], r["mode"]) == key and r["tests"] == ntests)
        require(all(type(r[k]) in (float, int) and math.isfinite(r[k]) and r[k] > 0
                    for k in ("wall_ms", "cpu_ms")))
        if calibration is not None:
            require(r["rule"] == {"S": "one", "C": "cyclic", "R": selected}[r["mode"]])
            require(r["digest"] == calibration["digest"] and len(r["each"]) == (1 if r["mode"] == "S" else 2))
            require(all(type(v) is int and v > 0 for v in r["each"]) and sum(r["each"]) == ntests)


def compare(rows, candidate, baseline="S"):
    samples = [r for r in rows if r["mode"] == candidate]
    controls = [r for r in rows if r["mode"] == baseline]
    require(samples and [r["block"] for r in samples] == [r["block"] for r in controls])
    gains = [100 * (1 - a["wall_ms"] / b["wall_ms"]) for a, b in zip(samples, controls, strict=True)]
    cpu_ratio = sum(r["cpu_ms"] for r in samples) / sum(r["cpu_ms"] for r in controls)
    times = [sorted(r["wall_ms"] for r in group) for group in (controls, samples)]
    p95 = [values[math.ceil(.95 * len(values)) - 1] for values in times]
    target, limit = (8, 1.10) if baseline == "C" else (15, 1.35)
    return dict(n=len(gains), faster=sum(v > 0 for v in gains), median_wall=list(map(median, times)),
                median_gain=median(gains), slowest_pair=min(gains), p95=p95, cpu_ratio=cpu_ratio,
                thresholds=dict(min_gain=target, max_cpu=limit),
                passed=median(gains) >= target and p95[1] <= p95[0] and cpu_ratio <= limit)


def prospective(records, choice, cal):
    winner = choice["selected"]
    check(records, cal["tests"], calibration=cal, selected=winner)
    groups = dict(cyclic_vs_serial=compare(records, "C"), selected_vs_serial=compare(records, "R"),
                  selected_vs_cyclic=compare(records, "R", "C"))
    preferred = "cyclic" if groups["cyclic_vs_serial"]["passed"] else "serial"
    if groups["selected_vs_serial"]["passed"] and groups["selected_vs_cyclic"]["passed"]:
        preferred = winner
    return dict(preferred=preferred, comparisons=groups)


def confirmation(records, pin):
    check(records, pin["tests"], pin["pairs"])
    for r in records:
        require(r["suite"] == "PASS" and type(r["exit"]) is int and r["exit"] == 0)
        require(all(pin[k] == r[k] for k in ("tree", "discovered", "python")))
    return dict(python=pin["python"], tests=pin["tests"], **compare(records, "P"))


def eligible(preferred, py312, py313):
    return preferred == "snake" and py312["passed"] and py313["passed"]


def summary():
    initial = load("profiles")
    model = profiles(initial)
    result = {"worker_trial": prospective(load("workers"), model, initial[0])}
    result["modeled"] = dict(selected=model["selected"], decision=model["decision"], holdout=model["holdout"])
    pins = set()
    for key, n in (("py312", 40), ("py313", 12)):
        pin = json.loads((DATA / (key + "-pin.json")).read_text(encoding="utf8"))
        require("py" + "".join(pin["python"].split(".")[:2]) == key and pin["pairs"] == n)
        pins.add((pin["tree"], pin["discovered"], pin["tests"]))
        result[key] = confirmation(load(key), pin)
    require(len(pins) == 1)
    result["offer_two_workers"] = eligible(result["worker_trial"]["preferred"], result["py312"], result["py313"])
    return result


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2))
