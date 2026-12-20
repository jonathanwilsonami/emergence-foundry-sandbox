"""Scripted robot policies: candidate behaviors for research experiments.

These are deliberately simple and LLM-free, so experiments measure the
decision method rather than foundation-model variability.

A policy is created fresh for every run by its factory (some keep internal
state) and is then called once per time step as `policy(world, rng)`. It
returns one action:

    ("move", direction) | ("pick", item_name) | ("wait",)

Research note: these policies read the `World` object directly. That is
allowed only inside the experiment harness, on isolated copies of the world.
Agents acting on the operational world still go through MCP.
"""

import random
from collections.abc import Callable

from emergence_foundry.sim.world import DIRECTIONS, World

Action = tuple
Policy = Callable[[World, random.Random], Action]


def _distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _step_toward(src: tuple[int, int], dst: tuple[int, int]) -> Action:
    """One move along x first, then y. Waits if already there."""
    if dst[0] > src[0]:
        return ("move", "east")
    if dst[0] < src[0]:
        return ("move", "west")
    if dst[1] > src[1]:
        return ("move", "north")
    if dst[1] < src[1]:
        return ("move", "south")
    return ("wait",)


def _item_here(world: World, items: dict) -> str | None:
    for name, pos in items.items():
        if tuple(pos) == world.robot:
            return name
    return None


def _nearest(world: World, items: dict) -> tuple[int, int] | None:
    if not items:
        return None
    # Sort by (distance, name) so ties break the same way every run.
    name = min(items, key=lambda n: (_distance(world.robot, tuple(items[n])), n))
    return tuple(items[name])


def greedy_nearest() -> Policy:
    """Knows every item's position; always heads for the nearest one."""

    def policy(world: World, rng: random.Random) -> Action:
        here = _item_here(world, world.items)
        if here:
            return ("pick", here)
        target = _nearest(world, world.items)
        return _step_toward(world.robot, target) if target else ("wait",)

    return policy


def scan_random_walk() -> Policy:
    """Sees only what `scan` shows; chases visible items, otherwise wanders randomly."""

    def policy(world: World, rng: random.Random) -> Action:
        visible = world.scan()["visible_items"]
        here = _item_here(world, visible)
        if here:
            return ("pick", here)
        target = _nearest(world, visible)
        if target:
            return _step_toward(world.robot, target)
        return ("move", rng.choice(sorted(DIRECTIONS)))

    return policy


def home_scan(fx: float, fy: float) -> Callable[[], Policy]:
    """Waits at a home cell; chases items it can see, then returns home.

    The home cell is given as a fraction of the grid, so (0.5, 0.5) is the
    center on any grid size. Different homes suit different item layouts,
    which makes the best home depend on the current state.
    """

    def factory() -> Policy:
        def policy(world: World, rng: random.Random) -> Action:
            visible = world.scan()["visible_items"]
            here = _item_here(world, visible)
            if here:
                return ("pick", here)
            target = _nearest(world, visible)
            if target:
                return _step_toward(world.robot, target)
            home = (round(fx * (world.size - 1)), round(fy * (world.size - 1)))
            return _step_toward(world.robot, home)

        return policy

    return factory


def sweep() -> Policy:
    """Patrols the grid in a fixed back-and-forth (serpentine) route, picking up what it lands on."""
    route: list[tuple[int, int]] = []
    state = {"index": None}

    def policy(world: World, rng: random.Random) -> Action:
        if not route:
            lane = [
                (x if y % 2 == 0 else world.size - 1 - x, y)
                for y in range(world.size)
                for x in range(world.size)
            ]
            route.extend(lane + lane[-2:0:-1])  # there and back again: a closed cycle
        here = _item_here(world, world.items)
        if here:
            return ("pick", here)
        if state["index"] is None or route[state["index"]] != world.robot:
            if world.robot in route:
                state["index"] = route.index(world.robot)
            else:
                return _step_toward(world.robot, route[0])
        state["index"] = (state["index"] + 1) % len(route)
        return _step_toward(world.robot, route[state["index"]])

    return policy


POLICIES: dict[str, Callable[[], Policy]] = {
    # Full-information reference: it reads every item position, which a robot
    # limited to `scan` could not. Useful as an upper reference, not a candidate.
    "greedy_nearest": greedy_nearest,
    # Scan-limited candidates:
    "scan_random_walk": scan_random_walk,
    "home_center": home_scan(0.5, 0.5),
    "home_sw": home_scan(0.25, 0.25),
    "home_se": home_scan(0.75, 0.25),
    "home_nw": home_scan(0.25, 0.75),
    "home_ne": home_scan(0.75, 0.75),
    "sweep": sweep,
}


def apply(world: World, action: Action) -> None:
    """Carry out one policy action on `world`."""
    kind = action[0]
    if kind == "move":
        world.move(action[1])
    elif kind == "pick":
        world.pick(action[1])
    elif kind != "wait":
        raise ValueError(f"Unknown action {action!r}")
