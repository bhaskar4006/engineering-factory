"""Enumerate every sign path, then check expected pair costs by simulation."""
import argparse
from collections import Counter
from itertools import product
from math import fsum
from pathlib import Path
from random import Random

from tools.confirm import decision, required

from .study import save, table

N = 16
WINS = required(N)


def outcomes(bits):
    fixed = sum(bits) >= WINS
    look = all(bits[:8])
    wins = 0
    for count, win in enumerate(bits, 1):
        wins += win
        action, _ = decision(N, count, wins, WINS)
        if action != "HOLD":
            break
    return ((fixed, N), (look or fixed, 8 if look else N), (action == "DISCUSS", count))


def enumerate_paths():
    counts = Counter()
    for bits in product((0, 1), repeat=N):
        result = outcomes(bits)
        counts[sum(bits), result] += 1
    return counts


def study(out):
    counts = enumerate_paths()
    paths = sum(counts.values())
    mismatches = sum(c for (_, (a, _, b)), c in counts.items() if a[0] != b[0])
    rows = []
    for i, p in enumerate((0.25, 0.5, 0.75, 0.9)):
        rng = Random(9140 + i)
        samples = [outcomes(tuple(rng.random() < p for _ in range(N))) for _ in range(10_000)]
        for j, method in enumerate(("full", "two_looks", "reject_only")):
            def expectation(k):
                return fsum(result[j][k] * c * p**w * (1 - p)**(N - w)
                            for (w, result), c in counts.items())
            rows.append((p, method, expectation(0), expectation(1),
                         sum(s[j][0] for s in samples) / len(samples),
                         sum(s[j][1] for s in samples) / len(samples)))
    out.mkdir(exist_ok=True, parents=True)
    table(out / "early.csv", ["win_probability", "method", "advance_probability",
          "expected_pairs", "simulated_advance_rate", "simulated_pairs"], rows)
    save(out / "early.json", {"sequences": paths, "different_advancement": mismatches})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    study(parser.parse_args().out)
