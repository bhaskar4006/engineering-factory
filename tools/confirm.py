"""Check one frozen finalist against a baseline on a fixed batch of fresh pairs."""
from fractions import Fraction
from math import comb


def sign_tail(n: int, wins: int) -> Fraction:
    """One-sided P[Binomial(n, .5) >= wins]. Count ties as misses."""
    if not 0 <= wins <= n:
        raise ValueError("invalid win count")
    return Fraction(sum(comb(n, i) for i in range(wins, n + 1)), 1 << n)
