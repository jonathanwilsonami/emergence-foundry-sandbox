"""Drive a world with a policy, and estimate the consequences of a decision.

`drive` advances any world under a policy, one action per `step_time`.
`rollout` is the predictive-model interface: it builds an isolated copy of a
world from a snapshot and drives that copy, so a hypothetical decision is
evaluated without touching operational state.

The predictive model here has the *same structure* as the environment it
models (only its randomness differs). That is a deliberate Phase 1
simplification: model error is zero by construction, so experiments isolate
the computing-budget allocation problem. Imperfect models are future work.
"""

import hashlib
import random
from dataclasses import dataclass

import simpy

from emergence_foundry.sim.policies import POLICIES, apply
from emergence_foundry.sim.world import World


def derive_seed(*keys) -> int:
    """A stable 63-bit seed from any sequence of keys (same keys, same seed, on any machine)."""
    digest = hashlib.sha256(repr(keys).encode()).digest()
    return int.from_bytes(digest[:8], "big") >> 1


@dataclass(frozen=True)
class Outcome:
    """What happened during one rollout or one operational decision period."""

    collected: int  # items picked up during the period: the objective (higher is better)
    expired: int  # items that expired during the period: used for the optional constraint


def drive(world: World, policy_name: str, horizon: float, seed: int, step_time: float = 1.0) -> Outcome:
    """Run `world` under `policy_name` for `horizon` time units and report the outcome."""
    policy = POLICIES[policy_name]()
    policy_rng = random.Random(seed)
    collected_before, expired_before = len(world.carrying), world.expired

    def robot():
        try:
            while True:
                apply(world, policy(world, policy_rng))
                yield world.env.timeout(step_time)
        except simpy.Interrupt:
            return

    process = world.env.process(robot())
    world.run_until(world.env.now + horizon)
    if process.is_alive:
        process.interrupt()  # stop driving; the world itself keeps running later
        world.env.step()  # deliver the interrupt now, at the current time
    return Outcome(
        collected=len(world.carrying) - collected_before,
        expired=world.expired - expired_before,
    )


def rollout(snapshot: dict, policy_name: str, horizon: float, seed: int) -> Outcome:
    """One stochastic replication: simulate `policy_name` from `snapshot` for `horizon`."""
    world = World.from_snapshot(snapshot, seed=derive_seed(seed, "world"))
    return drive(world, policy_name, horizon, seed=derive_seed(seed, "policy"))
