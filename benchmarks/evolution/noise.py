"""Fixed-score simulation. This never calls an AI or reads a CI history."""
import argparse
from collections import Counter
from math import sqrt
from pathlib import Path
from random import Random
from statistics import fmean

from tools.confirm import sign_tail

from .study import save, table

TRIALS = 10_000
TARGET = 3
PAIRS = 16
MODELS = ("normal", "mixture", "correlated")
CASES = {"neutral": [0] * 40, "boundary": [3] * 40, "useful": [6] * 40,
         "mixed": [6] * 4 + [0] * 36}
GATES = ("search_best", "one_fresh", "fresh_mean", "peek", "fixed")
# Exact critical values for the unadjusted sequence and the single final test.
CUTS = {n: next(w for w in range(n + 1) if 20 * sign_tail(n, w) <= 1)
        for n in range(5, PAIRS + 1)}


def decisions(best, fresh):
    wins = 0
    peek = False
    for n, gain in enumerate(fresh, 1):
        wins += gain > TARGET
        if n in CUTS and wins >= CUTS[n]:
            peek = True
    return dict(search_best=best > TARGET, one_fresh=fresh[0] > TARGET,
                fresh_mean=fmean(fresh) > TARGET, peek=peek, fixed=wins >= CUTS[PAIRS])


def simulate(model, case, seed, trials):
    rng = Random(seed)

    def noise():
        if model == "mixture":
            return rng.gauss(0, 12 if rng.random() < 0.1 else 2)
        return rng.gauss(0, 4)

    results, false, picked = Counter(), Counter(), 0
    for _ in range(trials):
        best, effect = max((true + noise(), true) for true in CASES[case])
        picked += effect > TARGET
        # Deliberately violate independence by sharing half the noise variance.
        if model == "correlated":
            common = noise()
            batch = [effect + (common + noise()) / sqrt(2) for _ in range(PAIRS)]
        else:
            batch = [effect + noise() for _ in range(PAIRS)]
        for method, advance in decisions(best, batch).items():
            results[method] += advance
            false[method] += advance and effect <= TARGET
    return picked, results, false


def study(out):
    rows, rates = [], {}
    for i, model in enumerate(MODELS):
        for j, case in enumerate(CASES):
            seed = 4006 + 10 * i + j
            picked, advances, false = simulate(model, case, seed, TRIALS)
            for method in GATES:
                rate = advances[method] / TRIALS
                rates[model, case, method] = rate
                rows.append((model, case, seed, method, TRIALS, picked, advances[method],
                             false[method], rate, sqrt(rate * (1 - rate) / TRIALS)))
    eligible = [m for m in GATES if all(rates[model, c, m] <= 0.05
                for model in MODELS[:2] for c in ("neutral", "boundary"))]
    def score(m):
        return (fmean(rates[d, "useful", m] for d in MODELS[:2]), m != "peek")
    selected = max(eligible, key=score, default=None)
    out.mkdir(exist_ok=True, parents=True)
    table(out / "noise.csv", ["model", "case", "seed", "method", "searches",
          "useful_picked", "advance", "false_advance", "rate", "mc_standard_error"], rows)
    save(out / "noise.json", {"selected": selected, "eligible": eligible,
         "pairs": PAIRS, "wins_required": CUTS[PAIRS],
         "exact_boundary_probability": float(sign_tail(PAIRS, CUTS[PAIRS]))})
    print("Selected", selected, "eligible", eligible)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    study(parser.parse_args().out)
