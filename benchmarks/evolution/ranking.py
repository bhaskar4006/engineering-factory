"""A finite rule space for replaying serial checks. Higher priority runs first."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from math import ceil
from statistics import fmean
from typing import NamedTuple

from .history import Cycle, History


class Rule(NamedTuple):
    window: int = 0          # Zero uses every training cycle.
    prior: float = 0
    cost_power: float = 0
    exposure_power: float = 0
    shared: bool = False     # One unit per failed cycle, split among failures.


CURRENT = Rule(-2)
SHORTEST = Rule(-1)
DENSITY = Rule(0, 1, 1)
CONTROLS = {"current": CURRENT, "shortest": SHORTEST, "failure_per_second": DENSITY}
AXES = ((0, 4, 8, 16, 32, 64, 128), (0, 0.0625, 0.25, 1, 4),
        (0, 0.5, 1, 1.5, 2), (0, 0.5, 1), (False, True))
# File order and shortest are controls only. Don't spend the search on aliases.
START = (DENSITY, Rule(0, 0, 1), Rule(0, 0, 0, 1), Rule(0, 0, 1, 1),
         Rule(0, 0.25, 0.5), Rule(0, 1, 1, 0, True), Rule(0, 0, 0.5, 1, True),
         Rule(4, 0, 1), Rule(8, 1, 1), Rule(16, 0, 0, 1), Rule(32, 1, 0.5, 1),
         Rule(64, 0.25, 1, 0, True), Rule(128, 0, 2), Rule(16, 4, 1.5, 0.5, True),
         Rule(32, 0, 0.5, 0.5))


def reorder(cycle: Cycle, rank: dict) -> Cycle:
    """Never use future durations or verdicts to place checks. Preserve every slot."""
    known = iter(sorted((c for c in cycle if c.name in rank), key=lambda c: rank[c.name]))
    return tuple(next(known) if c.name in rank else c for c in cycle)


def first_red(cycle: Cycle, rank: dict) -> int:
    elapsed = 0
    for check in reorder(cycle, rank):
        elapsed += check.ns
        if check.failed:
            return elapsed
    raise ValueError("need a failed cycle")


class Stats(NamedTuple):
    attempts: int
    failures: int
    credit: float
    mean: Fraction


def fit(cycles: tuple[Cycle, ...], window: int) -> dict[str, Stats]:
    totals = defaultdict(int)
    attempts = defaultdict(int)
    failures = defaultdict(int)
    credit = defaultdict(float)
    for index, cycle in enumerate(cycles):
        share = 1 / max(1, sum(c.failed for c in cycle))
        for name, ns, failed in cycle:
            totals[name] += ns
            attempts[name] += 1
            if failed and (not window or index >= len(cycles) - window):
                failures[name] += 1
                credit[name] += share
    return {name: Stats(n, failures[name], credit[name], Fraction(totals[name], n))
            for name, n in attempts.items()}


def priority(rule: Rule, s: Stats):
    if rule == CURRENT:
        return 0
    if rule == SHORTEST:
        return -s.mean
    if rule == DENSITY:
        return (1 + s.failures) / s.mean
    credit = s.credit if rule.shared else s.failures
    numerator = rule.prior + credit
    denominator = float(s.mean) ** rule.cost_power * s.attempts ** rule.exposure_power
    return float(f"{numerator / denominator:.12g}")


@dataclass(frozen=True)
class Score:
    loss: float
    p90: float


class Project:
    """Fix the fit/evaluation boundary once, before any rule is proposed."""

    def __init__(self, history: History):
        self.name = history.project
        self.digest = history.digest
        training, later = history.split()
        self.stats = {w: fit(training, w) for w in AXES[0]}
        self.train = [r for r in training if any(c.failed for c in r)]
        self.test = [r for r in later if any(c.failed for c in r)]
        self.sizes = (len(training), len(later))
        self.totals = [sum(c.ns for c in r) for r in self.test]

    def ranks(self, rule: Rule) -> dict:
        stats = self.stats[max(rule.window, 0)]
        values = {name: priority(rule, s) for name, s in stats.items()}
        tiers = {v: i for i, v in enumerate(sorted(set(values.values()), reverse=True))}
        return {name: tiers[v] for name, v in values.items()}

    def reference(self) -> str:
        def cost(key):
            rank = self.ranks(CONTROLS[key])
            return sum(first_red(c, rank) for c in self.train)
        return min(CONTROLS, key=cost)

    def score(self, rank: dict) -> Score:
        ratios = sorted(first_red(c, rank) / total
                        for c, total in zip(self.test, self.totals, strict=True))
        return Score(fmean(ratios), ratios[ceil(0.9 * len(ratios)) - 1])
