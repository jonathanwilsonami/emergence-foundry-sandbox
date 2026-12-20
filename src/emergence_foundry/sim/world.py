"""A tiny grid world simulated with SimPy.

A robot lives on a square grid. Every so often the simulator *triggers an
event*: a new item appears somewhere on the grid. The robot can move around,
scan for nearby items, and pick them up. Optionally, items expire if they are
not picked up within `item_ttl` time units.

This module knows nothing about MCP or LLMs. It is plain Python, so it can be
tested and reasoned about on its own.

The same class plays two roles:

* the *operational environment* (the MCP server owns one instance), and
* a *predictive model* of that environment: `snapshot()` captures the state as
  plain data and `from_snapshot()` builds an independent copy from it, so
  "what if" rollouts never touch operational state. The copy keeps the
  structure of the original but draws its own randomness from a new seed.
"""

import random

import simpy

DIRECTIONS = {"north": (0, 1), "south": (0, -1), "east": (1, 0), "west": (-1, 0)}


class World:
    def __init__(
        self,
        size: int = 5,
        seed: int | None = None,
        scan_range: int = 2,
        spawn_interval: tuple[int, int] = (10, 20),
        max_items: int = 5,
        item_ttl: float | None = None,
        log_events: bool = True,
        _start_time: float = 0.0,
        _next_spawn_at: float | None = None,
    ):
        self.env = simpy.Environment(initial_time=_start_time)
        self.rng = random.Random(seed)
        self.size = size
        self.scan_range = scan_range
        self.spawn_interval = tuple(spawn_interval)
        self.max_items = max_items
        self.item_ttl = item_ttl
        self.log_events = log_events

        self.robot = (0, 0)
        self.carrying: list[str] = []
        self.items: dict[str, tuple[int, int]] = {}  # item name -> (x, y)
        self.item_born: dict[str, float] = {}  # item name -> time it appeared
        self.events: list[str] = []  # human-readable event log
        self.spawn_count = 0
        self.expired = 0

        if _next_spawn_at is None:
            _next_spawn_at = self.env.now + self.rng.randint(*self.spawn_interval)
        self.next_spawn_at = _next_spawn_at

        # Register a SimPy process: a generator that SimPy runs over simulated time.
        self.env.process(self._spawn_items())

    # --- Simulation processes -------------------------------------------------

    def _spawn_items(self):
        """Every `spawn_interval` time units, a new item appears at a random cell."""
        while True:
            yield self.env.timeout(self.next_spawn_at - self.env.now)
            if len(self.items) < self.max_items:  # keep the world from filling up
                self.spawn_count += 1
                name = f"item-{self.spawn_count}"
                pos = (self.rng.randrange(self.size), self.rng.randrange(self.size))
                self._add_item(name, pos, born=self.env.now)
                self._log(f"{name} appeared at {pos}")
            self.next_spawn_at = self.env.now + self.rng.randint(*self.spawn_interval)

    def _add_item(self, name: str, pos: tuple[int, int], born: float) -> None:
        self.items[name] = pos
        self.item_born[name] = born
        if self.item_ttl is not None:
            self.env.process(self._expire(name, born + self.item_ttl))

    def _expire(self, name: str, at: float):
        yield self.env.timeout(max(0.0, at - self.env.now))
        if name in self.items:  # not picked up in time
            del self.items[name]
            self.item_born.pop(name, None)
            self.expired += 1
            self._log(f"{name} expired")

    def _log(self, message: str) -> None:
        if self.log_events:
            self.events.append(f"t={self.env.now:.0f}: {message}")

    # --- Time -----------------------------------------------------------------

    def run_until(self, t: float) -> None:
        """Advance simulated time to `t`, firing any events scheduled before it."""
        if t > self.env.now:
            self.env.run(until=t)

    # --- Snapshots (research interface; not exposed over MCP) ------------------

    def snapshot(self) -> dict:
        """The full world state as plain, JSON-serializable data."""
        return {
            "time": self.env.now,
            "size": self.size,
            "scan_range": self.scan_range,
            "spawn_interval": list(self.spawn_interval),
            "max_items": self.max_items,
            "item_ttl": self.item_ttl,
            "robot": list(self.robot),
            "carrying": list(self.carrying),
            "items": {name: list(pos) for name, pos in self.items.items()},
            "item_born": dict(self.item_born),
            "spawn_count": self.spawn_count,
            "expired": self.expired,
            "next_spawn_at": self.next_spawn_at,
        }

    @classmethod
    def from_snapshot(cls, snap: dict, seed: int | None = None, log_events: bool = False) -> World:
        """Build an independent world in the state `snap` describes.

        Future randomness (where and when items appear) comes from `seed`, not
        from the original world, so the copy is a model of the original's
        future rather than a replay of it.
        """
        world = cls(
            size=snap["size"],
            seed=seed,
            scan_range=snap["scan_range"],
            spawn_interval=tuple(snap["spawn_interval"]),
            max_items=snap["max_items"],
            item_ttl=snap["item_ttl"],
            log_events=log_events,
            _start_time=snap["time"],
            _next_spawn_at=snap["next_spawn_at"],
        )
        world.robot = tuple(snap["robot"])
        world.carrying = list(snap["carrying"])
        world.spawn_count = snap["spawn_count"]
        world.expired = snap["expired"]
        for name, pos in snap["items"].items():
            world._add_item(name, tuple(pos), born=snap["item_born"].get(name, snap["time"]))
        return world

    # --- Observations (read-only) ---------------------------------------------

    def get_state(self) -> dict:
        return {
            "time": self.env.now,
            "grid_size": self.size,
            "robot_position": self.robot,
            "carrying": list(self.carrying),
            "recent_events": self.events[-5:],
        }

    def scan(self) -> dict:
        """Items within `scan_range` steps (Manhattan distance) of the robot."""
        rx, ry = self.robot
        visible = {
            name: pos
            for name, pos in self.items.items()
            if abs(pos[0] - rx) + abs(pos[1] - ry) <= self.scan_range
        }
        return {"robot_position": self.robot, "visible_items": visible}

    # --- Actions (change the world) -------------------------------------------

    def move(self, direction: str) -> str:
        if direction not in DIRECTIONS:
            return f"Unknown direction '{direction}'. Use one of: {', '.join(DIRECTIONS)}."
        dx, dy = DIRECTIONS[direction]
        x, y = self.robot[0] + dx, self.robot[1] + dy
        if not (0 <= x < self.size and 0 <= y < self.size):
            return f"Blocked: moving {direction} would leave the grid. Still at {self.robot}."
        self.robot = (x, y)
        self._log(f"robot moved {direction} to {self.robot}")
        return f"Moved {direction}. Now at {self.robot}."

    def pick(self, item: str) -> str:
        if item not in self.items:
            return f"No item named '{item}' exists."
        if self.items[item] != self.robot:
            return f"{item} is at {self.items[item]}, but the robot is at {self.robot}."
        del self.items[item]
        self.item_born.pop(item, None)
        self.carrying.append(item)
        self._log(f"robot picked up {item}")
        return f"Picked up {item}."
