"""Small-sample statistics for the benchmark, standard library only.

Fisher's exact test (two-sided) for a 2x2 table of violated / not violated,
and Wilson score intervals for a proportion. With a few dozen checks per arm
these are the honest tools: no normal approximation, no pooling tricks.
"""
from __future__ import annotations

import random
from math import comb, sqrt


def fisher_exact(a: int, b: int, c: int, d: int) -> float:
    """Two-sided p-value for the table [[a, b], [c, d]].

    a, b: violations and non-violations in arm one; c, d: the same in arm two.
    Sums the probabilities of every table as or less likely than the observed.
    """
    row1, row2, col1, n = a + b, c + d, a + c, a + b + c + d
    if n == 0:
        return 1.0
    denom = comb(n, col1)

    def prob(x: int) -> float:
        return comb(row1, x) * comb(row2, col1 - x) / denom

    observed = prob(a)
    lo, hi = max(0, col1 - row2), min(row1, col1)
    return min(1.0, sum(p for p in (prob(x) for x in range(lo, hi + 1))
                        if p <= observed * (1 + 1e-9)))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for k successes out of n."""
    if n == 0:
        return (0.0, 1.0)
    phat = k / n
    denom = 1 + z * z / n
    centre = (phat + z * z / (2 * n)) / denom
    half = z * sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def compare(arms: dict[str, tuple[int, int]]) -> dict:
    """``arms`` maps arm name to (violations, checks). Returns CIs and p-values."""
    out: dict = {"ci": {}, "p": {}}
    for name, (k, n) in arms.items():
        lo, hi = wilson(k, n)
        out["ci"][name] = (round(lo, 4), round(hi, 4))
    names = list(arms)
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            (a, n1), (c, n2) = arms[x], arms[y]
            out["p"][f"{x} vs {y}"] = round(fisher_exact(a, n1 - a, c, n2 - c), 4)
    return out


def ratio_ci(pairs: list[tuple[float, float]], draws: int = 10000, seed: int = 7
             ) -> tuple[float, float, float]:
    """Ratio of means sum(a)/sum(b) over paired runs, with a 95% bootstrap interval.

    Each pair is the same ticket, model and pass under two arms, so resampling
    pairs keeps ticket difficulty matched between the arms.
    """
    if not pairs or not sum(b for _a, b in pairs):
        return (0.0, 0.0, 0.0)
    point = sum(a for a, _b in pairs) / sum(b for _a, b in pairs)
    rng = random.Random(seed)
    n = len(pairs)
    sims = []
    for _ in range(draws):
        sample = [pairs[rng.randrange(n)] for _ in range(n)]
        den = sum(b for _a, b in sample)
        if den:
            sims.append(sum(a for a, _b in sample) / den)
    sims.sort()
    return (point, sims[int(0.025 * len(sims))], sims[int(0.975 * len(sims)) - 1])
