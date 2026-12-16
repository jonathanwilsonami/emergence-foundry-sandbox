"""MCP server: the only door between agents and the simulated world.

It owns one `World` and exposes it as MCP tools. Any MCP client (our agent,
the Streamlit UI, or tools like MCP Inspector) can connect over HTTP.

Simulated time follows the wall clock: 1 simulated time unit = 1 real second.
Before every tool call we catch the simulation up to "now", so events (like
new items appearing) keep happening while you chat.
"""

import os
import time
from typing import Any

from mcp.server.fastmcp import FastMCP

from emergence_foundry.sim.world import World

mcp = FastMCP(
    "emergence-foundry-world",
    host=os.getenv("MCP_HOST", "127.0.0.1"),
    port=int(os.getenv("MCP_PORT", "8000")),
)

world = World(size=5)
_started = time.monotonic()


def _sync() -> None:
    world.run_until(time.monotonic() - _started)


@mcp.tool(structured_output=True)
def get_state() -> dict[str, Any]:
    """Get the current time, robot position, carried items, and recent world events."""
    _sync()
    return world.get_state()


@mcp.tool(structured_output=True)
def scan() -> dict[str, Any]:
    """Scan for items near the robot (within 2 steps). Returns item names and positions."""
    _sync()
    return world.scan()


@mcp.tool()
def move(direction: str) -> str:
    """Move the robot one cell. direction must be 'north', 'south', 'east', or 'west'.
    Coordinates are (x, y); north increases y, east increases x."""
    _sync()
    return world.move(direction)


@mcp.tool()
def pick(item: str) -> str:
    """Pick up an item by name. The robot must be on the same cell as the item."""
    _sync()
    return world.pick(item)


def main() -> None:
    print(f"MCP server on http://{mcp.settings.host}:{mcp.settings.port}/mcp")
    mcp.run(transport="streamable-http")
