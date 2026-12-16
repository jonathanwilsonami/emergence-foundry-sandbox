"""A tiny grid world simulated with SimPy.

A robot lives on a square grid. Every so often the simulator *triggers an
event*: a new item appears somewhere on the grid. The robot can move around,
scan for nearby items, and pick them up.

This module knows nothing about MCP or LLMs. It is plain Python, so it can be
tested and reasoned about on its own.
"""

import random

import simpy

DIRECTIONS = {"north": (0, 1), "south": (0, -1), "east": (1, 0), "west": (-1, 0)}


class World:
    def __init__(self, size: int = 5, seed: int | None = None, scan_range: int = 2):
        self.env = simpy.Environment()
        self.rng = random.Random(seed)
        self.size = size
        self.scan_range = scan_range

        self.robot = (0, 0)
        self.carrying: list[str] = []
        self.items: dict[str, tuple[int, int]] = {}  # item name -> (x, y)
        self.events: list[str] = []  # human-readable event log

        # Register a SimPy process: a generator that SimPy runs over simulated time.
        self.env.process(self._spawn_items())

    # --- Simulation processes -------------------------------------------------

    def _spawn_items(self):
        """Every 10-20 time units, a new item appears at a random cell."""
        count = 0
        while True:
            yield self.env.timeout(self.rng.randint(10, 20))
            if len(self.items) >= 5:  # keep the world from filling up
                continue
            count += 1
            name = f"item-{count}"
            pos = (self.rng.randrange(self.size), self.rng.randrange(self.size))
            self.items[name] = pos
            self._log(f"{name} appeared at {pos}")

    def _log(self, message: str) -> None:
        self.events.append(f"t={self.env.now:.0f}: {message}")

    # --- Time -----------------------------------------------------------------

    def run_until(self, t: float) -> None:
        """Advance simulated time to `t`, firing any events scheduled before it."""
        if t > self.env.now:
            self.env.run(until=t)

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
        self.carrying.append(item)
        self._log(f"robot picked up {item}")
        return f"Picked up {item}."
