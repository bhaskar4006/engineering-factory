"""Plan a research budget or test schedules before a locked evaluation."""
from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import inspect
import json
from pathlib import Path
from random import Random
from statistics import median
import sys
from typing import NamedTuple
from uuid import uuid4

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from factory import digest, encode
from tools.lab import paired, p90
from tools import research as ci

ROUNDS = 40
EXAMPLE_LOCK = "6e92802863c9ae0f8bc45cf32923f4841021e73a43026e0e08663ac940c0408d"
TARGET = 3
TRAIN_SEED = 831101
FINAL_SEED = 729017
SOLVERS = ("refine", "longest-first", "moves")


def exploration_minimum(budget):
    """Factory policy. Always round 37% up. This is separate from the classic cutoff."""
    ci.check(type(budget) is int and 2 <= budget <= ROUNDS, f"choose a budget from 2 to {ROUNDS}")
    return (37 * budget + 99) // 100


EXPLORE = exploration_minimum(ROUNDS)


def exploration_plan(budget, *, stop_on_record=False, patience=None):
    minimum = exploration_minimum(budget)
    ci.check(type(stop_on_record) is bool, "invalid stop rule")
    plan = {"budget": budget, "minimum_exploration": minimum, "remaining": budget - minimum}
    if patience is not None:
        ci.check(type(patience) is int and patience > 0, "patience must be a positive integer")
        ci.check(not stop_on_record, "choose only one early stop rule")
        plan["patience"] = patience
    if stop_on_record:
        plan["stop_on_record"] = True
    return plan


def stop_description(plan):
    if "patience" in plan:
        k = plan["patience"]
        misses = "one miss" if k == 1 else f"{k} consecutive misses"
        return f"stop after {misses} with a qualifying leader"
    return "stop on the next qualifying record" if plan.get("stop_on_record") else "use the full budget"


def search_complete(rule, step, leader):
    """Decide from this prefix only. The current trial has already updated the leader."""
    if step == rule["rounds"]:
        return True
    if not leader or step <= rule["exploration"]:
        return False
    if rule.get("stop_on_record"):
        return leader == step
    # A leader from broad exploration gets its full allowance of refinement trials.
    misses = step - max(rule["exploration"], leader)
    return "patience" in rule and misses >= rule["patience"]


def options(count):
    return f"{count} distinct option" + ("" if count == 1 else "s")


def show_plan(plan):
    print(f"Explore at least {options(plan['minimum_exploration'])} "
          f"before narrowing the search. Budget {plan['budget']}.")
    remaining = plan["remaining"]
    unit = "trial remains" if remaining == 1 else "trials remain"
    print(f"Up to {remaining} {unit} for refinement. Keep earlier results.")
    print(f"After exploration, {stop_description(plan)}.")
    if "patience" in plan:
        print("A miss is a distinct trial that does not beat the leader. A new leader resets the count.")
        if plan["patience"] >= remaining:
            print("This patience value leaves no room to stop before the budget.")
    print("Measure against the same baseline. A repeat or retry adds no new option.")
    print("If blocked before the minimum, report inconclusive. Confirm the winner on fresh data.")


class Policy(NamedTuple):
    setup_ms: int
    tail_pct: int
    solver: str


ORIGINAL = Policy(0, 0, "refine")


def synthetic(seed):
    """Model check timings that omit a per-check startup cost from earlier estimates."""
    rng = Random(seed)
    cases = []
    for _ in range(40):
        workers = rng.randint(3, 6)
        count = rng.randint(3 * workers, 7 * workers)
        times = [rng.randint(300, 8_000) for _ in range(count)]
        for i in rng.sample(range(count), rng.randint(1, workers)):
            times[i] += rng.randint(9_000, 34_000)
        setup = rng.randint(2_500, 5_500)
        actual = [t * rng.randint(92, 108) // 100 + setup for t in times]
        cases.append(dict(workers=workers, estimate_ms=times, actual_ms=actual,
                          baseline=ci.allocate("refine", times, workers)))
    return cases


def window(path, seed):
    if path is None:
        return synthetic(seed)
    runs = ci.load_cases(path)
    return [case | {"baseline": ci.allocate("refine", **ci.forecast(case))} for case in runs]


def assign(policy, estimate_ms, workers):
    """Adjust for startup and uncertainty in unusually long checks, using forecasts only."""
    mid = int(median(estimate_ms))
    costs = [t + policy.setup_ms + policy.tail_pct * max(0, t - mid) // 100 for t in estimate_ms]
    if policy.solver != "moves":
        return ci.allocate(policy.solver, costs, workers)
    groups = ci.allocate("refine", costs, workers)
    # Pair swaps preserve shard sizes. Try moving one check, which can correct count imbalance.
    for _ in range(3):
        loads = [0] * workers
        for t, group in zip(costs, groups):
            loads[group] += t
        low = min(range(workers), key=loads.__getitem__)
        high = max(range(workers), key=loads.__getitem__)
        gap = loads[high] - loads[low]
        options = [i for i, group in enumerate(groups) if group == high and costs[i] < gap]
        if not options:
            break
        move = min(options, key=lambda i: abs(gap - 2 * costs[i]))
        groups[move] = low
    return groups


def schedules(policy, cases):
    return [assign(policy, **ci.forecast(case)) for case in cases]


def grouping_digest(plans):
    """On equivalent workers only the groups matter. Normalize labels within each build."""
    normalized = []
    for assignment in plans:
        labels = {}
        normalized.append([labels.setdefault(worker, len(labels)) for worker in assignment])
    return digest(normalized)


def distance(a, b, setup):
    return (abs(a.setup_ms - b.setup_ms) * 10 / setup + abs(a.tail_pct - b.tail_pct) / 5
            + 5 * (a.solver != b.solver))


def gain(stats):
    before, after = stats["total_ms"]
    return 100 * (before - after) / before


def utility(stats):
    # A bad tail steers the next proposal away even if the median looked promising.
    a, b = stats["p90_ms"]
    penalty = max(0, -stats["worst_gain_pct"] - ci.WORST_LIMIT) + max(0, 100 * (b - a) / a)
    return stats["median_gain_pct"] + 0.2 * gain(stats) - 2 * penalty


def acquisition(item, observed, anchor, step, minimum=EXPLORE):
    """A small nearest-neighbor surrogate trades unexplored distance for measured utility."""
    closest = sorted((distance(item, pol, anchor), i) for i, (pol, _) in enumerate(observed))[:3]
    novelty, parent = closest[0]
    # Add the three neighbors in the same order as the JS replay. Python 3.12
    # changed float sum(), which otherwise changes the winner of near ties.
    numerator = denominator = 0.0
    for d, i in closest:
        numerator += utility(observed[i][1]) / (1 + d)
        denominator += 1 / (1 + d)
    expected = numerator / denominator
    weight = .85 if step <= minimum else .10
    return expected + weight * novelty, parent, round(expected, 3)


def rank(result):
    return result["median_gain_pct"], -result["total_ms"][1]


def critique(result, leader, reasons):
    if reasons:
        return "DISCARD", ", ".join(reasons)
    if rank(result) <= rank(leader):
        return "DISCARD", f"did not beat incumbent median {leader['median_gain_pct']:.2f}% and total-time tie-break"
    if result["median_gain_pct"] == leader["median_gain_pct"]:
        return "KEEP", "matched median, improved total elapsed time"
    return "KEEP", f"passed gates and raised median from {leader['median_gain_pct']:.2f}%"


def secretary(rows, observe=EXPLORE):
    """Explanatory counterfactual. The actual optimizer can recall prior candidates."""
    def admissible(row):
        return not ci.failures(row["score"], TARGET)
    threshold = max((rank(r["score"]) for r in rows[:observe] if admissible(r)), default=(0, 0))
    return next((row["round"] for row in rows[observe:]
                 if admissible(row) and rank(row["score"]) > threshold), None)


def observation_count(budget):
    """Exact classical cutoff for a random, one-choice sequence, used only for comparison."""
    ci.check(type(budget) is int and 1 <= budget <= ROUNDS, f"choose a budget from 1 to {ROUNDS}")
    # Skipping zero accepts the first candidate. Prefer the longer sample on an exact tie.
    best = (Fraction(1, budget), 0)
    tail = Fraction(0)
    for r in range(budget - 1, 0, -1):
        tail += Fraction(1, r)
        best = max(best, (tail * r / budget, r))
    return best[1]


def replay(lock, budget=None, observe=None):
    """Compare two choices using a prefix of the original training order. Never rescore the holdout."""
    available = len(lock["rounds"])
    if budget is None:
        budget = available
    cutoff = observation_count(budget)
    if observe is None:
        observe = cutoff
    ci.check(type(observe) is int and 0 <= observe < budget, "observe fewer trials than your budget")
    ci.check(budget <= available, f"only {available} trials were recorded")
    check_history(lock)
    rows = lock["rounds"][:budget]
    retained = [row["round"] for row in rows if row["action"] == "KEEP"]
    first = secretary(rows, observe)
    rule = lock["protocol"]
    actual = {"budget": rule["rounds"], "minimum_exploration": rule["exploration"],
              "trials": available, "selected_round": lock["selected_round"],
              "stop_on_record": rule.get("stop_on_record", False), "version": lock["version"]}
    if "patience" in rule:
        actual["patience"] = rule["patience"]
    return {"recorded": actual, "budget": budget,
            "minimum_exploration": exploration_minimum(budget) if budget > 1 else None,
            "classic_observe": cutoff, "observe": observe, "first_record": first,
            "unused": 0 if first is None else budget - first, "improvements": retained,
            "best_round": retained[-1] if retained else None}


def show_replay(result):
    def choice(n):
        return f"round {n}" if n else "no qualifying choice"

    print("Recorded scheduling trials only. No new builds, model calls or releases.")
    actual = result["recorded"]
    selected = choice(actual["selected_round"]) if actual["selected_round"] else "the current schedule"
    print(f"Original run — budget {actual['budget']}, exploration {actual['minimum_exploration']}, "
          f"completed {actual['trials']}, kept {selected}.")
    if "patience" in actual:
        print(f"Original stop rule — {stop_description(actual)}.")
    if result["minimum_exploration"] is not None:
        print(f"For a new search of this size, explore at least {options(result['minimum_exploration'])} "
              "before narrowing.")
    unit = "trial" if result["budget"] == 1 else "trials"
    print(f"Observe {result['observe']} of {result['budget']} {unit}. "
          f"The classic secretary problem suggests {result['classic_observe']} for random order.")
    print(f"Stop at the next qualifying record — {choice(result['first_record'])}. "
          f"Unused trials — {result['unused']}.")
    if result["best_round"]:
        print(f"Keep the best qualifying result across the budget — {choice(result['best_round'])}.")
    else:
        print("No option qualified. Keep the current schedule.")
    print("This order adapted to feedback. A training result needs independent validation.")


def protocol(budget=ROUNDS, stop_on_record=False, *, version=2, patience=None):
    """Bind selection to the implementation and acceptance criteria before validation."""
    plan = exploration_plan(budget, stop_on_record=stop_on_record, patience=patience)
    ci.check(type(version) is int and version in (1, 2), "unknown training version")
    if version == 1:
        ci.check(budget == ROUNDS and not stop_on_record and patience is None, "invalid historical search settings")
    functions = [assign, synthetic, schedules, assess, evaluate, ci.allocate, ci.score,
                 ci.elapsed, ci.failures, ci.valid_plan, ci.forecast, paired]
    return {
        "evaluator_sha256": digest([inspect.getsource(f) for f in functions]),
        "target_pct": TARGET, "worst_limit_pct": ci.WORST_LIMIT,
        "p90_may_increase": False, "total_must_decrease": True,
        "rounds": budget, "exploration": plan["minimum_exploration"], "synthetic_seed": FINAL_SEED,
        **({"distinct_by": "worker_groups", "stop_on_record": stop_on_record} if version == 2 else {}),
        **({"patience": patience} if patience is not None else {}),
    }


def check_history(lock):
    """Recompute the leader and the first permissible stop at every recorded step."""
    version = lock["version"]
    ci.check(type(version) is int and version in (1, 2), "unknown training version")
    ci.check(lock["mode"] in ("synthetic", "local"), "unknown training mode")
    ci.check(lock["target_pct"] == TARGET and lock["baseline"] == ORIGINAL._asdict(),
             "invalid target or baseline")
    rule, rows = lock["protocol"], lock["rounds"]
    budget = rule["rounds"]
    plan = exploration_plan(budget, stop_on_record=rule.get("stop_on_record", False),
                            patience=rule.get("patience"))
    ci.check("patience" not in rule or (version == 2 and "patience" in plan), "invalid patience rule")
    minimum = plan["minimum_exploration"]
    ci.check(type(rows) is list and minimum < len(rows) <= budget, "incomplete training history")
    ci.check(rule["exploration"] == minimum, "exploration minimum changed")
    seen = set()
    best, leader, first = None, 0, None
    for i, row in enumerate(rows, 1):
        phase = "explore" if i <= minimum else "focus"
        ci.check(row["round"] == i and row["phase"] == phase, "invalid training order or phase")
        ci.check(row["schedule_digest"] not in seen, "repeated schedule in training")
        seen.add(row["schedule_digest"])
        score = row["score"]
        keep = not ci.failures(score, TARGET) and (best is None or rank(score) > rank(best))
        if keep:
            leader, best = i, score
            if i > minimum and first is None:
                first = i
        ci.check(row["action"] == ("KEEP" if keep else "DISCARD") and row["incumbent"] == leader,
                 "inconsistent training result")
        ci.check(search_complete(rule, i, leader) == (i == len(rows)), "incomplete training history or invalid stop")
    selected = rows[leader - 1]["policy"] if leader else ORIGINAL._asdict()
    ci.check(lock["selected_round"] == leader and lock["selected_policy"] == selected
             and lock["secretary_first_record"] == first, "selection does not match training")


def search(cases, mode, budget=ROUNDS, stop_on_record=False, *, patience=None):
    rule = protocol(budget, stop_on_record, patience=patience)
    minimum = rule["exploration"]
    errors = [a - e for c in cases for a, e in zip(c["actual_ms"], c["estimate_ms"])]
    # The first proposal tests the median observed startup residual.
    anchor = max(100, int(median(errors)))
    first = Policy(anchor, 0, "refine")
    grid = [Policy(anchor * x // 10, y, z) for x in range(21)
            for y in (-20, -10, 0, 10, 20) for z in SOLVERS]
    grid.remove(ORIGINAL)
    original = [case["baseline"] for case in cases]
    observed = [(ORIGINAL, ci.score(cases, original))]
    seen = {grouping_digest(original)}
    rows, leader = [], 0
    for step in range(1, budget + 1):
        # Recompute the candidate ranking from the accumulated evidence after every trial.
        candidates = [(acquisition(p, observed, anchor, step, minimum), p) for p in grid]
        candidates.sort(key=lambda item: item[0][0], reverse=True)
        if step == 1:
            candidates.sort(key=lambda item: item[1] != first)
        for (_, parent, expected), proposed in candidates:
            grid.remove(proposed)
            plans = schedules(proposed, cases)
            fingerprint = grouping_digest(plans)
            if fingerprint not in seen:
                break
        else:
            # Flat data can yield fewer genuinely different schedules than requested.
            raise ValueError(f"inconclusive, too few distinct schedules for {budget} trials. "
                             "Choose a more varied window.")
        seen.add(fingerprint)
        stats = ci.score(cases, plans)
        reasons = ci.failures(stats, TARGET)
        action, reason = critique(stats, observed[leader][1], reasons)
        if action == "KEEP":
            leader = step
        observed.append((proposed, stats))
        rows.append({
            "round": step, "phase": "explore" if step <= minimum else "focus",
            "policy": proposed._asdict(), "nearest_prior": parent, "predicted_utility": expected,
            "schedule_digest": digest(plans), "score": stats, "action": action,
            "critique": reason, "incumbent": leader,
        })
        if search_complete(rule, step, leader):
            break
    lock = {
        "version": 2, "mode": mode, "protocol": rule, "training_digest": digest(cases),
        "identities": sorted(ci.identities(cases)), "anchor_ms": anchor,
        "target_pct": TARGET, "baseline": ORIGINAL._asdict(), "rounds": rows,
        "secretary_first_record": secretary(rows, minimum), "selected_round": leader,
        "selected_policy": observed[leader][0]._asdict(),
    }
    check_history(lock)
    return lock


def assess(policy, cases):
    plans = schedules(policy, cases)
    stats = ci.score(cases, plans)
    before = [ci.elapsed(c, c["baseline"]) for c in cases]
    after = [ci.elapsed(c, p) for c, p in zip(cases, plans)]
    detail = paired(before, after)
    return {"score": stats, "gate_failures": ci.failures(stats, TARGET),
            "median_interval_pct": detail["interval_pct"], "before_ms": before, "after_ms": after}


def evaluate(lock, cases):
    ci.check(not set(lock["identities"]).intersection(ci.identities(cases)), "holdout overlaps training")
    policy = Policy(**lock["selected_policy"])
    primary = assess(policy, cases)
    # Stress tests are post-selection diagnostics. No results enter search().
    perfect = [c | {"estimate_ms": c["actual_ms"],
                    "baseline": ci.allocate("refine", c["actual_ms"], c["workers"])} for c in cases]
    rng = Random(5103)
    noisy = [c | {"actual_ms": [max(1, t * rng.randint(60, 140) // 100) for t in c["actual_ms"]]}
             for c in cases]
    plans = schedules(policy, cases)
    loo = [ci.score(cases[:i] + cases[i+1:], plans[:i] + plans[i+1:]) for i in range(len(cases))]
    return {
        "lock_digest": digest(lock), "holdout_digest": digest(cases),
        "decision": "KEEP_BASELINE" if primary["gate_failures"] else "DISCUSS_SHADOW_TEST",
        "primary": primary, "perfect_estimates": assess(policy, perfect), "extra_jitter": assess(policy, noisy),
        "omit_one": {"pass_count": sum(not ci.failures(s, TARGET) for s in loo),
                     "cases": len(cases), "min_median_pct": min(s["median_gain_pct"] for s in loo),
                     "max_median_pct": max(s["median_gain_pct"] for s in loo)},
    }


def write_json(path, data):
    with ci.exclusive(path) as stream:
        stream.write(encode(data) + b"\n")


def ledger(path, lock):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("trial phase startup_ms tail_pct solver nearest forecast median_pct total_gain_pct worst_pct p90_ms wins action incumbent critique".split())
        for row in lock["rounds"]:
            stats, p = row["score"], row["policy"]
            writer.writerow([row["round"], row["phase"], p["setup_ms"], p["tail_pct"], p["solver"],
                             row["nearest_prior"], row["predicted_utility"],
                             round(stats["median_gain_pct"], 3), round(gain(stats), 3),
                             round(stats["worst_gain_pct"], 3), stats["p90_ms"][1],
                             stats["wins"], row["action"], row["incumbent"], row["critique"]])


def train(folder, path, budget=ROUNDS, stop_on_record=False, *, patience=None):
    plan = exploration_plan(budget, stop_on_record=stop_on_record, patience=patience)
    print(f"Explore {options(plan['minimum_exploration'])} first. "
          f"Then {stop_description(plan)} within {budget} trials.")
    mode = "synthetic" if path is None else "local"
    lock = search(window(path, TRAIN_SEED), mode, budget, stop_on_record, patience=patience)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_json(folder / "lock.json", lock)
    ledger(folder / "rounds.csv", lock)
    kept = sum(r["action"] == "KEEP" for r in lock["rounds"])
    decision = (f"locked round {lock['selected_round']}" if kept else
                "kept the current schedule because no option qualified")
    unit = "improvement" if kept == 1 else "improvements"
    print(f"{len(lock['rounds'])} distinct trials • {kept} {unit} • {decision}")
    if patience is not None:
        print("Stopped at the budget." if len(lock["rounds"]) == budget else "Stopped at the patience limit.")
    print("Training commitment", digest(lock))
    return digest(lock)


def read_lock(folder, expected):
    lock = ci.parse(ci.small_file(folder / "lock.json", 256 * 1024))
    ci.check(digest(lock) == expected, "training commitment mismatch")
    rule = lock["protocol"]
    ci.check(isinstance(rule, dict) and rule == protocol(rule["rounds"], rule.get("stop_on_record", False),
                                                        version=lock["version"], patience=rule.get("patience")),
             "evaluator or protocol changed")
    check_history(lock)
    return lock


def validate(folder, expected, path):
    lock = read_lock(folder, expected)
    ci.check((path is None) == (lock["mode"] == "synthetic"), "holdout mode mismatch")
    ci.check(not (folder / "results.json").exists(), "final results already exist")
    # The fresh evaluation window is generated or loaded only after checking the lock.
    result = evaluate(lock, window(path, FINAL_SEED))
    write_json(folder / "results.json", result)
    for kind in ("primary", "perfect_estimates", "extra_jitter"):
        item = result[kind]
        print(f"{kind:20} {item['score']['median_gain_pct']:6.2f}% median gain"
              f" • {', '.join(item['gate_failures']) or 'passed'}")
    print(result["decision"], folder)
    return result


# A distinct second experiment. No calibration window is a previous or future test window.
# Each row fixes the calibration regime, calibration seed, final regime and final seed.
REGIMES = {
    "setup": ("setup", 971203, "setup", 973207),
    "accurate": ("accurate", 490603, "accurate", 492107),
    "noisy": ("noisy", 610101, "noisy", 617807),
    "abrupt": ("setup", 320801, "accurate", 327809),
}


def regime(kind, seed):
    data = synthetic(seed)
    if kind == "accurate":
        for case in data:
            case["estimate_ms"] = case["actual_ms"][:]
            case["baseline"] = ci.allocate("refine", **ci.forecast(case))
    elif kind == "noisy":
        rng = Random(seed + 1)
        for case in data:
            case["actual_ms"] = [max(1, t * rng.randint(60, 140) // 100) for t in case["actual_ms"]]
    else:
        ci.check(kind == "setup", "unrecognized calibration regime")
    return data


def gate(policy, past):
    """Decide from a prior chronological window. The evaluation input is unavailable."""
    errors = [[a - e for a, e in zip(c["actual_ms"], c["estimate_ms"])] for c in past]
    pooled = [e for build in errors for e in build]
    middle = median(pooled)
    positive = sum(e > 0 for e in pooled) / len(pooled)
    spread = p90([abs(e - middle) for e in pooled])
    split = len(errors) // 2
    drift = abs(median(median(build) for build in errors[:split])
                - median(median(build) for build in errors[split:]))
    offset = policy.setup_ms
    reasons = []
    if len(past) < 20:
        reasons.append("fewer than 20 prior builds")
    if not offset or not .5 * offset <= middle <= 1.5 * offset:
        reasons.append("median residual outside fitted setup range")
    if positive < .80:
        reasons.append("underestimation is inconsistent")
    if spread > .60 * offset:
        reasons.append("high residual spread")
    if drift > .40 * offset:
        reasons.append("first and second halves differ")
    return {
        "calibration_digest": digest(past), "builds": len(past),
        "median_residual_ms": middle, "underestimated_fraction": positive,
        "p90_deviation_ms": spread, "half_drift_ms": drift, "reasons": reasons,
        "selected_policy": (ORIGINAL if reasons else policy)._asdict(),
    }


def gate_protocol(rule=None):
    return {"original": protocol() if rule is None else rule,
            "regimes": {key: list(v) for key, v in REGIMES.items()},
            "gate_sha256": digest([inspect.getsource(fn) for fn in (regime, gate, gated_result)])}


def reserve(used, cases):
    ids = ci.identities(cases)
    ci.check(used.isdisjoint(ids), "overlap between experiment windows")
    used.update(ids)


def calibrate(parent, expected, output, path=None, prior=None):
    lock = read_lock(parent, expected)
    ci.check((path is None) == (lock["mode"] == "synthetic"), "calibration mode mismatch")
    result = ci.parse(ci.small_file(parent / "results.json", 256 * 1024))
    ci.check(result["lock_digest"] == expected, "earlier evaluation used another commitment")
    ci.check((prior is None) == (path is None), "supply previous local holdout with --prior")
    previous = window(prior, FINAL_SEED)
    ci.check(digest(previous) == result["holdout_digest"], "wrong previous holdout")
    used = set(lock["identities"])
    reserve(used, previous)
    policy = Policy(**lock["selected_policy"])
    decisions = {}
    for name in REGIMES if path is None else ("local",):
        past = regime(*REGIMES[name][:2]) if path is None else window(path, 0)
        reserve(used, past)
        decisions[name] = gate(policy, past)
    record = {
        "parent": expected, "mode": lock["mode"], "protocol": gate_protocol(lock["protocol"]),
        "fitted": policy._asdict(), "decisions": decisions, "used": sorted(used),
    }
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_json(output / "gate.json", record)
    for name, outcome in decisions.items():
        print(name, "retain baseline" if outcome["reasons"] else "trial fitted policy")
    print("Calibration commitment", digest(record))
    return digest(record)


def read_gate(folder, expected):
    record = ci.parse(ci.small_file(folder / "gate.json", 256 * 1024))
    ci.check(digest(record) == expected, "calibration commitment mismatch")
    original = record["protocol"]["original"]
    rule = protocol(original["rounds"], original.get("stop_on_record", False),
                    version=2 if "distinct_by" in original else 1, patience=original.get("patience"))
    ci.check(record["protocol"] == gate_protocol(rule), "calibration protocol changed")
    return record


def gated_result(record, name, cases):
    decision = record["decisions"][name]
    chosen = Policy(**decision["selected_policy"])
    result = assess(chosen, cases)
    if decision["reasons"]:
        status = "RETAINED_BASELINE"
    elif result["gate_failures"]:
        status = "REJECT"
    else:
        status = "DISCUSS_SHADOW_TEST"
    return {"decision": status, "holdout_digest": digest(cases),
            "always_fitted": assess(Policy(**record["fitted"]), cases), "gated": result}


def validate_gate(folder, expected, path=None):
    record = read_gate(folder, expected)
    ci.check((path is None) == (record["mode"] == "synthetic"), "holdout mode mismatch")
    ci.check(not (folder / "gate-results.json").exists(), "gate evaluation already recorded")
    used = set(record["used"])
    results = {}
    for name in record["decisions"]:
        cases = regime(*REGIMES[name][2:]) if path is None else window(path, 0)
        reserve(used, cases)
        item = gated_result(record, name, cases)
        results[name] = item
        print(f"{name:12} {item['decision']:20} "
              f"always {item['always_fitted']['score']['median_gain_pct']:.2f}%"
              f" • gated {item['gated']['score']['median_gain_pct']:.2f}%")
    write_json(folder / "gate-results.json", {"commitment": expected, "results": results})
    return results


def preview(folder, commitment, name, job, context):
    """A separate operational check. A change in timing semantics cancels the preview."""
    if (folder / "gate.json").exists():
        options = read_gate(folder, commitment)["decisions"]
        ci.check(name in options, "choose the correct --regime")
        policy = Policy(**options[name]["selected_policy"])
        results, key = folder / "gate-results.json", "commitment"
    else:
        policy = Policy(**read_lock(folder, commitment)["selected_policy"])
        results, key = folder / "results.json", "lock_digest"
    status = "unvalidated"
    if results.is_file():
        evidence = ci.parse(ci.small_file(results, 256 * 1024))
        ci.check(evidence[key] == commitment, "results belong to another experiment")
        status = (evidence["results"][name] if key == "commitment" else evidence)["decision"]
    if context != "unchanged" or status != "DISCUSS_SHADOW_TEST":
        policy = ORIGINAL
    return {"timing_context": context, "evaluation": status, "policy": policy._asdict(),
            "assignment": assign(policy, **job)}


def add_stop_options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--stop-on-record", action="store_true",
                       help="Stop at the first new qualifying record after exploring at least 37%%")
    group.add_argument("--patience", type=int, metavar="K",
                       help="After exploration, stop after K distinct trials fail to improve a qualifying leader")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    explore = commands.add_parser("explore", help="Plan the minimum exploration for any experiment")
    explore.add_argument("--budget", type=int, required=True, help="2 to 40 distinct alternatives")
    add_stop_options(explore)
    explore.add_argument("--json", action="store_true", help="Print the plan as JSON")
    compare = commands.add_parser("replay", help="Compare stopping early with remembering the best trial")
    compare.add_argument("--budget", type=int, help="Use the first 1 to 40 recorded trials")
    compare.add_argument("--observe", type=int, help="Change the initial sample size for the one-choice rule")
    compare.add_argument("--local", nargs=2, metavar=("FOLDER", "COMMITMENT"),
                         help="Use a trusted training folder and its original commitment")
    compare.add_argument("--json", action="store_true", help="Print the comparison as JSON")
    for name in ("train", "validate", "demo", "plan", "calibrate", "validate-gate"):
        cmd = commands.add_parser(name)
        if name == "demo":
            cmd.add_argument("folder", type=Path, nargs="?",
                             default=Path("reports") / ("iteration-" + uuid4().hex))
        else:
            cmd.add_argument("folder", type=Path)
        if name in ("validate", "plan", "calibrate", "validate-gate"):
            cmd.add_argument("commitment")
        if name in ("train", "demo"):
            cmd.add_argument("--budget", type=int, default=ROUNDS, help="2 to 40 distinct trials (default 40)")
            add_stop_options(cmd)
        if name in ("validate", "train", "calibrate", "validate-gate"):
            cmd.add_argument("--data", type=Path, help="use a local tools/research.py window")
        if name == "calibrate":
            cmd.add_argument("output", type=Path)
            cmd.add_argument("--prior", type=Path, help="previous local holdout")
        if name == "plan":
            cmd.add_argument("forecast", type=Path)
            cmd.add_argument("--regime", choices=(*REGIMES, "local"), default="local")
            cmd.add_argument("--context", choices=("unchanged", "changed", "unknown"),
                             default="unknown", help="timing and runner conditions since calibration")
    args = parser.parse_args(argv)
    try:
        if args.mode == "explore":
            plan = exploration_plan(args.budget, stop_on_record=args.stop_on_record, patience=args.patience)
            if args.json:
                print(json.dumps(plan))
            else:
                show_plan(plan)
        elif args.mode == "replay":
            folder, commitment = (args.local if args.local else
                                  (Path(__file__).resolve().parents[1] / "examples/iterations/ci", EXAMPLE_LOCK))
            outcome = replay(read_lock(Path(folder), commitment), args.budget, args.observe)
            if args.json:
                print(json.dumps(outcome))
            else:
                show_replay(outcome)
        elif args.mode == "demo":
            print("Synthetic example, 40 training builds and 40 held-out builds")
            original = train(args.folder, None, args.budget, args.stop_on_record, patience=args.patience)
            validate(args.folder, original, None)
            second = args.folder / "calibration"
            validate_gate(second, calibrate(args.folder, original, second))
        elif args.mode == "train":
            train(args.folder, args.data, args.budget, args.stop_on_record, patience=args.patience)
        elif args.mode == "validate":
            validate(args.folder, args.commitment, args.data)
        elif args.mode == "calibrate":
            calibrate(args.folder, args.commitment, args.output, args.data, args.prior)
        elif args.mode == "validate-gate":
            validate_gate(args.folder, args.commitment, args.data)
        else:
            raw = ci.parse(ci.small_file(args.forecast, 4096))
            job = ci.forecast(raw)
            ci.check(raw == job, "supply workers and estimates only")
            print(json.dumps(preview(args.folder, args.commitment, args.regime, job, args.context)))
    except (OSError, ValueError, KeyError, IndexError, TypeError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
