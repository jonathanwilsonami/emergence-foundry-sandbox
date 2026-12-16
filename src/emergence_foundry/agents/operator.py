"""Operator agent: an open LLM (via Ollama) that acts on the world through MCP.

How one turn works:
  1. Connect to the MCP server and ask it which tools it offers.
  2. Hand those tools to the LLM (LangChain's standard tool-calling agent loop).
  3. The LLM decides to call tools (or not), sees the results, and answers.

Run in a terminal:  uv run python -m emergence_foundry.agents.operator
"""

import asyncio
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_ollama import ChatOllama

load_dotenv()

MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")

SYSTEM_PROMPT = """You operate a robot in a small simulated grid world.
Use your tools to observe and act; never guess the world's state.
Positions are (x, y). New items appear over time, so scan to find them.
To pick up an item, move onto its cell first, then pick it.
Keep answers short."""


def mcp_client() -> MultiServerMCPClient:
    return MultiServerMCPClient(
        {"world": {"transport": "streamable_http", "url": MCP_SERVER_URL}}
    )


async def ask(messages: list[dict]) -> list:
    """Run the agent on a chat history; return the new messages it produced
    (tool calls, tool results, and the final answer)."""
    tools = await mcp_client().get_tools()
    agent = create_agent(
        ChatOllama(model=MODEL, temperature=0),
        tools,
        system_prompt=SYSTEM_PROMPT,
    )
    result = await agent.ainvoke({"messages": messages})
    return result["messages"][len(messages):]


def describe_tool_calls(new_messages: list) -> list[str]:
    """One line per tool the agent called, e.g. "move({'direction': 'north'})"."""
    return [
        f"{call['name']}({call['args']})"
        for msg in new_messages
        for call in getattr(msg, "tool_calls", [])
    ]


async def _terminal_chat() -> None:
    print(f"Model: {MODEL} | MCP: {MCP_SERVER_URL}  (Ctrl+C to quit)")
    history: list[dict] = []
    while True:
        history.append({"role": "user", "content": input("\nyou> ")})
        new = await ask(history)
        for line in describe_tool_calls(new):
            print(f"  [tool] {line}")
        answer = new[-1].content
        print(f"agent> {answer}")
        history.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    try:
        asyncio.run(_terminal_chat())
    except (KeyboardInterrupt, EOFError):
        pass
