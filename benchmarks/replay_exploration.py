"""Rebuild a fixed scheduling study from measured serial durations. No CI or test execution."""
from contextlib import redirect_stdout
from datetime import datetime
import hashlib
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import iterate as it

DATA = Path(__file__).with_name("verification") / "exploration-timings.jsonl"
TRACE_SHA = "7997c70ea29b3388f63a9114f54ad04838b7112a0c906eed8db6afbc9e04a477"
TEST_IDS = "c2b81cf85e4cf9c5db1650145a828d657d56475941497b644134121e3770d92a"
TRAIN = "a12149fefe055c4961845c92ac0539d40276ddc2962eed6a20c4798e0e35c73c"
GATE = "499620f59387e6a276cd3abb8fe94e65c3175cc0e52f6608d2f979adc9745c8a"
WINDOWS = (("training", 10), ("first-eval", 10), ("calibration", 20), ("second-eval", 10))


def read_trace():
    raw = DATA.read_bytes().replace(b"\r\n", b"\n")
    it.ci.check(hashlib.sha256(raw).hexdigest() == TRACE_SHA, "unexpected timing file")
    rows = [json.loads(line) for line in raw.splitlines()]
    it.ci.check(len(rows) == sum(n + 1 for _, n in WINDOWS), "missing or extra measurements")
    modules = sorted(rows[0]["by_module"])
    it.ci.check(len(modules) == 35, "unexpected module count")
    last = None
    for n, row in enumerate(rows, 1):
        observed = datetime.fromisoformat(row["observed"])
        it.ci.check(row["index"] == n and (last is None or observed > last), "measurements out of order")
        last = observed
        it.ci.check(row["digest"] == TEST_IDS and row["tests"] == 526
                    and sorted(row["by_module"]) == modules, "test inventory changed")
    return rows, modules


def cases(rows, modules, name, size):
    """Use only the previous observation in this window to forecast a build."""
    it.ci.check(len(rows) == size + 1 and all(row["window"] == name and row["step"] == k
                for k, row in enumerate(rows)), "wrong window or missing forecast")
    result = []
    for prior, actual in zip(rows, rows[1:]):
        estimates = [prior["by_module"][key] for key in modules]
        result.append({"workers": 2, "estimate_ms": estimates,
                       "baseline": it.ci.allocate("refine", estimates, 2),
                       "actual_ms": [actual["by_module"][key] for key in modules]})
    return result


def replay():
    rows, modules = read_trace()
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        root = Path(tmp)
        i = 0
        for name, size in WINDOWS:
            batch = cases(rows[i:i + size + 1], modules, name, size)
            (root / name).write_text(json.dumps(batch), encoding="utf-8")
            i += size + 1
        run, gate = root / "run", root / "run/calibration"
        train = it.train(run, root / "training", budget=10, stop_on_record=True)
        it.ci.check(train == TRAIN, "training choice or history changed")
        lock = it.read_lock(run, train)
        first = it.validate(run, train, root / "first-eval")
        key = it.calibrate(run, train, gate, root / "calibration", root / "first-eval")
        it.ci.check(key == GATE, "calibration changed")
        final = it.validate_gate(gate, key, root / "second-eval")["local"]
    return {
        "serial_runs": len(rows),
        "modeled_builds": sum(n for _, n in WINDOWS),
        "minimum": lock["protocol"]["exploration"],
        "alternatives": len(lock["rounds"]),
        "best_training_median_pct": round(max(r["score"]["median_gain_pct"] for r in lock["rounds"]), 3),
        "selected_policy": lock["selected_policy"],
        "first_evaluation": first["decision"],
        "final_evaluation": final["decision"],
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
