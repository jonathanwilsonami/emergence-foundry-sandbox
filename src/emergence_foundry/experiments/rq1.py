"""RQ1 benchmark: choosing a policy within a deadline when simulation run times vary.

One run of the benchmark:

1. For each macro-replication, start an *operational* world from its own seed
   and warm it up under the fallback policy.
2. At each decision cycle, take a snapshot of the operational world. Every
   method must choose one candidate policy for the next `horizon` time units,
   using rollouts from the snapshot, within each computing budget.
3. Score each choice against an *oracle*: a separate, large Monte Carlo
   estimate of every policy's true mean outcome from that same snapshot.
4. Advance the operational world by one horizon under the oracle-best policy,
   so every method is scored on the identical sequence of decision states
   (a paired comparison). Closed-loop runs, where each method's own choices
   drive its own world, are a possible later extension.

Common random numbers: replication k of policy p at a given decision has the
same outcome and the same cost for every method and every budget, so
differences between methods come from allocation alone.
"""

import math
import random
import statistics
from collections import defaultdict
from collections.abc import Iterator

from emergence_foundry.experiments.manifest import NO_SIMULATION, Manifest
from emergence_foundry.selection.allocation import ALLOCATORS
from emergence_foundry.selection.procedure import select_under_budget
from emergence_foundry.sim.rollout import Outcome, derive_seed, drive, rollout
from emergence_foundry.sim.world import World


def _lognormal_cost(mean: float, cv: float, rng: random.Random) -> float:
    """A positive, right-skewed run time with the given mean and coefficient of variation."""
    if cv == 0:
        return mean
    sigma2 = math.log(1 + cv**2)
    return rng.lognormvariate(math.log(mean) - sigma2 / 2, math.sqrt(sigma2))


def _violated(m: Manifest, outcome: Outcome) -> bool:
    return m.constraint is not None and outcome.expired > m.constraint.max_expired


def run(m: Manifest) -> Iterator[tuple[str, dict]]:
    """Run the benchmark, yielding ("state", record) and ("decision", record) pairs."""
    for rep in range(m.macroreps):
        world = World(seed=derive_seed(m.seed, "operational", rep), log_events=False, **m.environment)
        drive(world, m.fallback_policy, m.warmup, seed=derive_seed(m.seed, "warmup", rep))

        for d in range(m.decisions):
            snap = world.snapshot()

            # --- Oracle: the reference answer, from an independent random stream.
            truth, truth_se, truth_pviol = {}, {}, {}
            for p in m.policies:
                outs = [
                    rollout(snap, p, m.horizon, derive_seed(m.seed, "oracle", rep, d, p, k))
                    for k in range(m.oracle_reps)
                ]
                values = [o.collected for o in outs]
                truth[p] = statistics.fmean(values)
                truth_se[p] = statistics.stdev(values) / math.sqrt(len(values))
                truth_pviol[p] = statistics.fmean(_violated(m, o) for o in outs)
            safe = {
                p: m.constraint is None or truth_pviol[p] <= m.constraint.alpha for p in m.policies
            }
            safe_policies = [p for p in m.policies if safe[p]]
            best = max(safe_policies, key=truth.get) if safe_policies else None

            yield "state", {
                "macrorep": rep,
                "decision": d,
                "sim_time": snap["time"],
                "items_on_grid": len(snap["items"]),
                "oracle_mean": truth,
                "oracle_se": truth_se,
                "oracle_violation_prob": truth_pviol if m.constraint else None,
                "oracle_safe": safe if m.constraint else None,
                "oracle_best": best,
            }

            sample = _sampler(m, snap, rep, d)

            for budget in m.budgets:
                for method in m.methods:
                    yield "decision", _decide(m, rep, d, budget, method, sample, truth, safe, best)

            # --- Advance the operational world through this decision period.
            drive(world, best or m.fallback_policy, m.horizon, seed=derive_seed(m.seed, "operate", rep, d))


def _sampler(m: Manifest, snap: dict, rep: int, d: int):
    """Replication k of policy p: (objective, violated?, cost), with common random
    numbers and a cache shared by every method and budget at this decision state."""
    cache: dict[tuple[str, int], tuple[float, bool, float]] = {}

    def sample(p: str, k: int) -> tuple[float, bool, float]:
        if (p, k) not in cache:
            out = rollout(snap, p, m.horizon, derive_seed(m.seed, "sample", rep, d, p, k))
            cost_rng = random.Random(derive_seed(m.seed, "cost", rep, d, p, k))
            cost = _lognormal_cost(m.cost_mean[p], m.cost_cv, cost_rng)
            cache[(p, k)] = (float(out.collected), _violated(m, out), cost)
        return cache[(p, k)]

    return sample


def _decide(m, rep, d, budget, method, sample, truth, safe, best) -> dict:
    alpha = m.constraint.alpha if m.constraint else None
    if method == NO_SIMULATION:
        chosen, status, reps, used, wasted, feasible = m.fallback_policy, "no_simulation", {}, 0.0, 0.0, {}
    else:
        res = select_under_budget(
            m.policies, sample, ALLOCATORS[method], budget, m.n0, m.fallback_policy, alpha
        )
        chosen, status, reps = res.chosen, res.status, res.reps
        used, wasted, feasible = res.compute_used, res.compute_wasted, res.feasible

    regret = truth[best] - truth[chosen] if best else None
    return {
        "macrorep": rep,
        "decision": d,
        "budget": budget,
        "method": method,
        "chosen": chosen,
        "status": status,
        "oracle_best": best,
        "correct": chosen == best,
        "good": regret is not None and regret <= m.indifference_zone,
        "regret": regret,
        "reps": reps,
        "total_reps": sum(reps.values()),
        "compute_used": used,
        "compute_wasted": wasted,
        "deadline_miss": status == "deadline_miss",
        "abstained": status == "abstained",
        # Constraint metrics (None when the manifest has no constraint):
        "unsafe_acceptance": (status == "selected" and not safe[chosen]) if m.constraint else None,
        # The truly best safe policy was judged infeasible (abstaining counts if one existed).
        "false_rejection": (
            best is not None and feasible.get(best) is False
            if m.constraint and status in ("selected", "abstained")
            else None
        ),
    }


def summarize(decisions: list[dict]) -> list[dict]:
    """Aggregate decision records per (budget, method)."""
    groups: dict[tuple[float, str], list[dict]] = defaultdict(list)
    for r in decisions:
        groups[(r["budget"], r["method"])].append(r)

    def rate(rows, key):
        vals = [r[key] for r in rows if r[key] is not None]
        return statistics.fmean(vals) if vals else None

    rows = []
    for (budget, method), rs in sorted(groups.items()):
        regrets = [r["regret"] for r in rs if r["regret"] is not None]
        rows.append(
            {
                "budget": budget,
                "method": method,
                "n": len(rs),
                "pcs": rate(rs, "correct"),
                "p_good": rate(rs, "good"),
                "mean_regret": statistics.fmean(regrets) if regrets else None,
                "se_regret": (
                    statistics.stdev(regrets) / math.sqrt(len(regrets)) if len(regrets) > 1 else None
                ),
                "mean_reps": statistics.fmean(r["total_reps"] for r in rs),
                "deadline_miss_rate": rate(rs, "deadline_miss"),
                "abstention_rate": rate(rs, "abstained"),
                "unsafe_acceptance_rate": rate(rs, "unsafe_acceptance"),
                "false_rejection_rate": rate(rs, "false_rejection"),
                "mean_compute_used": statistics.fmean(r["compute_used"] for r in rs),
                "mean_compute_wasted": statistics.fmean(r["compute_wasted"] for r in rs),
            }
        )
    return rows


def summary_table(rows: list[dict]) -> str:
    """The summary as a Markdown table."""

    def f(x, digits=3):
        return "–" if x is None else f"{x:.{digits}f}"

    lines = [
        (
            "| Budget | Method | n | PCS | P(good) | Mean regret (± SE) | Reps | Deadline miss "
            "| Abstain | Unsafe accept | False reject | Wasted compute |"
        ),
        "|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['budget']:g} | {r['method']} | {r['n']} | {f(r['pcs'])} | {f(r['p_good'])} "
            f"| {f(r['mean_regret'])} ± {f(r['se_regret'])} | {r['mean_reps']:.1f} "
            f"| {f(r['deadline_miss_rate'])} | {f(r['abstention_rate'])} "
            f"| {f(r['unsafe_acceptance_rate'])} | {f(r['false_rejection_rate'])} "
            f"| {f(r['mean_compute_wasted'], 2)} |"
        )
    return "\n".join(lines)
