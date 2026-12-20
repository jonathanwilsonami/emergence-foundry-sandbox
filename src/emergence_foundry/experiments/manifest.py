"""Experiment manifests: one TOML file fully describes one experiment.

A manifest plus the git commit it ran against is enough to reproduce a run.
See `experiments/manifests/` at the repository root for examples.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from emergence_foundry.selection.allocation import ALLOCATORS
from emergence_foundry.sim.policies import POLICIES

NO_SIMULATION = "no_simulation"  # baseline method: skip simulation, always use the fallback policy


@dataclass(frozen=True)
class Constraint:
    max_expired: int  # a decision period "violates" if more items than this expire
    alpha: float  # tolerated probability of a violation


@dataclass(frozen=True)
class Manifest:
    name: str
    description: str
    seed: int
    macroreps: int
    decisions: int
    environment: dict  # keyword arguments for World(...)
    warmup: float
    horizon: float
    policies: list[str]
    fallback_policy: str
    budgets: list[float]
    n0: int
    cost_mean: dict[str, float]
    cost_cv: float
    methods: list[str]
    oracle_reps: int
    indifference_zone: float
    constraint: Constraint | None
    raw: dict  # the parsed file, stored with the results

    @classmethod
    def load(cls, path: str | Path) -> Manifest:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
        exp, env, dec = raw["experiment"], dict(raw["environment"]), raw["decision"]
        comp, meth, ev = raw["compute"], raw["methods"], raw["evaluation"]
        warmup = env.pop("warmup", 0)
        if "spawn_interval" in env:
            env["spawn_interval"] = tuple(env["spawn_interval"])
        con = raw.get("constraint")
        m = cls(
            name=exp["name"],
            description=exp.get("description", ""),
            seed=exp["seed"],
            macroreps=exp["macroreps"],
            decisions=exp["decisions"],
            environment=env,
            warmup=warmup,
            horizon=dec["horizon"],
            policies=list(dec["policies"]),
            fallback_policy=dec["fallback_policy"],
            budgets=[float(b) for b in comp["budgets"]],
            n0=comp["n0"],
            cost_mean={k: float(v) for k, v in comp["cost_mean"].items()},
            cost_cv=float(comp["cost_cv"]),
            methods=list(meth["methods"]),
            oracle_reps=ev["oracle_reps"],
            indifference_zone=float(ev["indifference_zone"]),
            constraint=Constraint(con["max_expired"], float(con["alpha"])) if con else None,
            raw=raw,
        )
        m.validate()
        return m

    def validate(self) -> None:
        problems = []
        unknown = [p for p in self.policies if p not in POLICIES]
        if unknown:
            problems.append(f"unknown policies {unknown}; known: {sorted(POLICIES)}")
        if self.fallback_policy not in self.policies:
            problems.append("fallback_policy must be one of the policies")
        missing = [p for p in self.policies if p not in self.cost_mean]
        if missing:
            problems.append(f"compute.cost_mean is missing {missing}")
        if any(c <= 0 for c in self.cost_mean.values()) or self.cost_cv < 0:
            problems.append("cost_mean must be positive and cost_cv non-negative")
        bad = [m for m in self.methods if m not in ALLOCATORS and m != NO_SIMULATION]
        if bad:
            problems.append(f"unknown methods {bad}; known: {sorted(ALLOCATORS) + [NO_SIMULATION]}")
        if self.n0 < 2:
            problems.append("n0 must be at least 2 (variances need two samples)")
        if self.constraint and "item_ttl" not in self.environment:
            problems.append("a constraint on expired items needs environment.item_ttl")
        if problems:
            raise ValueError("Invalid manifest: " + "; ".join(problems))
