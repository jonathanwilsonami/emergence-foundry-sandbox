"""Choosing the best alternative from stochastic samples under a computing budget.

Allocators are pure functions over sample statistics: they know nothing about
the simulator, so the same allocator can later be used with other models.

* `equal`  — round-robin: every alternative gets the same number of samples.
* `ocba`   — Optimal Computing Budget Allocation (Chen et al., 2000), the
             asymptotic allocation rule for maximizing the probability of
             correct selection, applied sequentially one replication at a time.

Note: classical OCBA assumes every replication costs the same. Replication
costs vary in the RQ1 benchmark, which is exactly the gap RQ1 is about;
`ocba` is included here as the established baseline, not as the answer.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

_VAR_FLOOR = 1e-6  # avoids division by zero when a sample has no spread yet
_GAP_FLOOR = 1e-6  # avoids division by zero when two means are tied


@dataclass
class Stats:
    """Running sample statistics for one alternative (Welford's algorithm)."""

    n: int = 0
    mean: float = 0.0
    _m2: float = 0.0

    def add(self, x: float) -> None:
        self.n += 1
        delta = x - self.mean
        self.mean += delta / self.n
        self._m2 += delta * (x - self.mean)

    @property
    def var(self) -> float:
        return self._m2 / (self.n - 1) if self.n > 1 else 0.0


Allocator = Callable[[dict[str, Stats], int], str]


def _least_sampled(stats: dict[str, Stats]) -> str:
    # Insertion order breaks ties, so the choice is deterministic.
    return min(stats, key=lambda k: stats[k].n)


def equal(stats: dict[str, Stats], n0: int) -> str:
    """Next alternative to sample under equal (round-robin) allocation."""
    return _least_sampled(stats)


def ocba_targets(stats: dict[str, Stats]) -> dict[str, float]:
    """OCBA target proportions for maximization (they sum to 1)."""
    best = max(stats, key=lambda k: stats[k].mean)
    sd = {k: math.sqrt(max(s.var, _VAR_FLOOR)) for k, s in stats.items()}
    others = [k for k in stats if k != best]
    if not others:
        return {best: 1.0}
    # N_i ∝ (σ_i / δ_i)², where δ_i is the gap to the best mean.
    weight = {
        k: (sd[k] / max(stats[best].mean - stats[k].mean, _GAP_FLOOR)) ** 2 for k in others
    }
    # N_b = σ_b · sqrt(Σ_{i≠b} N_i² / σ_i²)
    weight[best] = sd[best] * math.sqrt(sum(weight[k] ** 2 / sd[k] ** 2 for k in others))
    total = sum(weight.values())
    return {k: weight[k] / total for k in stats}


def ocba(stats: dict[str, Stats], n0: int) -> str:
    """Next alternative to sample under sequential OCBA (n0 samples each first)."""
    if any(s.n < n0 for s in stats.values()):
        return _least_sampled(stats)
    targets = ocba_targets(stats)
    n_next = sum(s.n for s in stats.values()) + 1
    return max(stats, key=lambda k: targets[k] * n_next - stats[k].n)


ALLOCATORS: dict[str, Allocator] = {"equal": equal, "ocba": ocba}
