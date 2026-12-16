"""Streamlit chat UI.

Run:  uv run streamlit run src/emergence_foundry/ui/app.py

Left sidebar: a live view of the world (read straight from the MCP server).
Main area: chat with the operator agent.
"""

import asyncio

import streamlit as st

from emergence_foundry.agents.operator import (
    MODEL,
    ask,
    describe_tool_calls,
    mcp_client,
)

st.set_page_config(page_title="Emergence Foundry", page_icon="🤖")
st.title("Emergence Foundry")
st.caption(f"Chat with an operator agent · model: `{MODEL}`")


async def get_state() -> dict:
    # The UI uses MCP too: it's the only door to the world.
    async with mcp_client().session("world") as session:
        result = await session.call_tool("get_state")
        return result.structuredContent


def draw_grid(state: dict) -> str:
    size = state["grid_size"]
    rx, ry = state["robot_position"]
    rows = []
    for y in reversed(range(size)):  # north (high y) at the top
        rows.append(" ".join("R" if (x, y) == (rx, ry) else "." for x in range(size)))
    return "\n".join(rows)


# --- Sidebar: world view ---------------------------------------------------
with st.sidebar:
    st.header("World")
    st.button("Refresh")
    try:
        state = asyncio.run(get_state())
        st.metric("Sim time", f"{state['time']:.0f}")
        st.code(draw_grid(state), language=None)
        st.write("Carrying:", state["carrying"] or "nothing")
        st.write("Recent events:")
        for event in reversed(state["recent_events"]):
            st.text(event)
    except Exception as exc:  # noqa: BLE001 - any failure here just means "server unreachable"
        st.error(f"Can't reach the MCP server. Is it running?\n\n{exc}")

# --- Chat ------------------------------------------------------------------
if "history" not in st.session_state:
    st.session_state.history = []  # [{"role": ..., "content": ..., "tools": [...]}]

for msg in st.session_state.history:
    with st.chat_message(msg["role"]):
        for line in msg.get("tools", []):
            st.caption(f"🔧 {line}")
        st.markdown(msg["content"])

if prompt := st.chat_input("Ask the robot something, e.g. 'scan for items'"):
    st.session_state.history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"), st.spinner("Thinking..."):
        chat = [{"role": m["role"], "content": m["content"]} for m in st.session_state.history]
        new = asyncio.run(ask(chat))
        tools = describe_tool_calls(new)
        for line in tools:
            st.caption(f"🔧 {line}")
        st.markdown(new[-1].content)

    st.session_state.history.append(
        {"role": "assistant", "content": new[-1].content, "tools": tools}
    )
    st.rerun()  # refresh the sidebar so the world view reflects what the agent did
