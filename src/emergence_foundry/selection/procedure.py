"""Select an alternative within a fixed computing budget, measured on a virtual clock.

Each replication has a cost (its simulated run time) that is only known once
it has run. Replications are charged to a `ComputeClock`. If a replication
would take longer than the time left, it is cut off at the deadline: the
remaining budget is spent and wasted, and its result is lost.

Using a *virtual* clock instead of real wall-clock time keeps experiments
exactly reproducible and fast, while the cost model still captures variable,
unpredictable replication run times. A real-time mode can be added later to
check results against actual timings.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from emergence_foundry.selection.allocation import Allocator, Stats


@dataclass
class ComputeClock:
    budget: float
    used: float = 0.0
    wasted: float = 0.0

    def charge(self, cost: float) -> bool:
        """Spend `cost`. Returns False (and spends the rest of the budget) if it does not fit."""
        if cost <= 0:
            raise ValueError("Replication costs must be positive.")
        if self.used + cost <= self.budget:
            self.used += cost
            return True
        self.wasted += self.budget - self.used
        self.used = self.budget
        return False


# sample(alternative, index) -> (objective value, constraint violated?, cost)
Sampler = Callable[[str, int], tuple[float, bool, float]]


@dataclass
class SelectionResult:
    chosen: str
    status: str  # "selected" | "deadline_miss" (too few samples) | "abstained" (none feasible)
    reps: dict[str, int]
    means: dict[str, float]
    violation_rates: dict[str, float]
    feasible: dict[str, bool] = field(default_factory=dict)
    compute_used: float = 0.0
    compute_wasted: float = 0.0


def select_under_budget(
    alternatives: list[str],
    sample: Sampler,
    allocator: Allocator,
    budget: float,
    n0: int,
    fallback: str,
    alpha: float | None = None,
) -> SelectionResult:
    """Sample sequentially until the budget runs out, then choose.

    The choice is the alternative with the highest sample mean, among those
    whose sample constraint-violation rate is at most `alpha` (if given).
    If any alternative has fewer than `n0` samples when time runs out, that is
    a deadline miss and `fallback` is used. If no alternative looks feasible,
    the procedure abstains and `fallback` is used.

    The feasibility check is a naive plug-in estimate with no confidence
    guarantee: it is a baseline, not a runtime-assurance method.
    """
    stats = {a: Stats() for a in alternatives}
    violations = dict.fromkeys(alternatives, 0)
    clock = ComputeClock(budget)

    while True:
        name = allocator(stats, n0)
        value, violated, cost = sample(name, stats[name].n)
        if not clock.charge(cost):
            break
        stats[name].add(value)
        violations[name] += int(violated)

    reps = {a: s.n for a, s in stats.items()}
    means = {a: s.mean for a, s in stats.items()}
    rates = {a: violations[a] / s.n if s.n else 0.0 for a, s in stats.items()}
    result = SelectionResult(
        chosen=fallback,
        status="deadline_miss",
        reps=reps,
        means=means,
        violation_rates=rates,
        compute_used=clock.used,
        compute_wasted=clock.wasted,
    )
    if any(n < n0 for n in reps.values()):
        return result

    candidates = list(alternatives)
    if alpha is not None:
        result.feasible = {a: rates[a] <= alpha for a in alternatives}
        candidates = [a for a in alternatives if result.feasible[a]]
        if not candidates:
            result.status = "abstained"
            return result

    result.chosen = max(candidates, key=lambda a: means[a])
    result.status = "selected"
    return result
