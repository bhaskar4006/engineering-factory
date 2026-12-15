"""Compare matched candidate budgets, with cached, deterministic offline scores."""
from array import array
from collections import Counter
from hashlib import sha256
from random import Random
from statistics import fmean, median
from typing import NamedTuple

from .ranking import AXES, START, Project, Rule

METHODS = ("checkpoint", "random", "leader", "specialists")
BUDGET = 40
SEEDS = range(37)


class Result(NamedTuple):
    loss: float
    rule: Rule
    projects: tuple[float, ...]


class Evaluator:
    """Cache across repeats. Each independent search pays for every new order."""

    def __init__(self, projects: list[Project]):
        self.projects = projects
        self.cache = {}

    def measure(self, rule: Rule, seen: set) -> Result | None:
        if rule not in self.cache:
            ranks = [p.ranks(rule) for p in self.projects]
            signature = sha256()
            for rank in ranks:
                signature.update(array("I", rank.values()).tobytes())
            key = signature.digest()
            if key in seen:
                return None
            losses = tuple(p.score(r).loss for p, r in zip(self.projects, ranks, strict=True)
                           if p.test)
            self.cache[rule] = key, Result(fmean(losses), rule, losses)
        key, result = self.cache[rule]
        if key in seen:
            return None
        seen.add(key)
        return result


def propose(method: str, results: list[Result], rng: Random) -> Rule:
    if method == "random":
        return Rule(*(rng.choice(a) for a in AXES))
    leader = min(results)
    genes = list(leader.rule)
    if method == "specialists":
        # Choose a random project on which a different solution is better.
        specialists = [min(results, key=lambda r: (r.projects[i], r))
                       for i in range(len(leader.projects))]
        alternatives = [r for r in specialists if r != leader]
        if alternatives:
            donor = rng.choice(alternatives)
            genes = [rng.choice(pair) for pair in zip(genes, donor.rule, strict=True)]
    elif method != "leader":
        raise ValueError("unknown search method")
    # Most mutations change a single choice. Two-axis moves can escape a tie.
    for i in rng.sample(range(len(AXES)), rng.choice((1, 1, 2))):
        genes[i] = rng.choice([v for v in AXES[i] if v != genes[i]])
    return Rule(*genes)


def search(evaluator: Evaluator, method: str, seed: int) -> tuple[list[Result], int]:
    rng = Random(seed)
    seen, results = set(), []
    for rule in START:
        result = evaluator.measure(rule, seen)
        if result is None:
            raise ValueError("checkpoint includes duplicate fitted priorities")
        results.append(result)
    retries = 0
    if method != "checkpoint":
        while len(results) < BUDGET:
            rule = propose(method, results, rng)
            result = evaluator.measure(rule, seen)
            if result is None:
                retries += 1
                if retries > 5000:
                    raise ValueError("exhausted distinct proposals")
                continue
            results.append(result)
    return results, retries


def tune(projects: list[Project]):
    evaluator = Evaluator(projects)
    log, comparison = [], {}
    for method in METHODS:
        winners, runs = [], []
        for seed in SEEDS:
            results, retries = search(evaluator, method, seed)
            winner = min(results)
            winners.append(winner)
            runs.append(results)
            log.append((method, seed, len(results), retries,
                        results.index(winner) + 1, winner.loss, *winner.rule))
        counts = Counter(winners)
        chosen = min(counts, key=lambda r: (-counts[r], r))
        losses = [w.loss for w in winners]
        comparison[method] = {
            "evaluations": len(runs[0]), "median_loss": median(losses),
            "min_loss": min(losses), "max_loss": max(losses),
            "rule": chosen.rule, "frequency": counts[chosen], "rule_loss": chosen.loss,
            "beats_checkpoint": sum(w.loss < min(run[:len(START)]).loss
                                    for w, run in zip(winners, runs, strict=True)),
        }
    selected = min(METHODS, key=lambda m: comparison[m]["median_loss"])
    seed = next(r[1] for r in log
                if r[0] == selected and Rule(*r[6:]) == comparison[selected]["rule"])
    ledger = search(evaluator, selected, seed)[0]
    return {"method": selected, "rule": comparison[selected]["rule"],
            "methods": comparison, "seed_for_ledger": seed,
            "distinct_rules_scored": len(evaluator.cache)}, log, ledger
