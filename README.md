
# Emergence Foundry

**The experimental research, engineering, and technology development environment of Emergence Laboratory.**

*Physical AI · Composable Intelligence · Agentic Systems · Adaptive Autonomy*

## Overview

## Research Direction

## MVP Architecture

![Intelligence Kernel MVP Architecture](project-site/images/design/agentic_cps_kernel_mvp.svg)

| Component | Package | Role |
|---|---|---|
| World Simulator | `emergence_foundry.sim` | SimPy discrete-event simulation of the physical environment |
| MCP Server | `emergence_foundry.mcp_server` | Exposes environment tools: `move`, `pick`, `scan`, `get_state` |
| Agents | `emergence_foundry.agents` | LangGraph operator agent and read-only conversational agent |
| Observability | `emergence_foundry.observability` | LangSmith and OpenTelemetry tracing |
| User Interface | `emergence_foundry.ui` | Streamlit interface for interaction and system inspection |

### Architectural Boundaries

**Core rule: MCP is the only door to the world.**

Agents never import or call the simulator directly. Every agent observation and action passes through the MCP server, establishing a consistent interface for validation, tracing, and execution.

- The operator agent can observe and act through authorized tools.
- The conversational agent is read-only and may only use non-mutating tools.
- The environment maintains its own state independently of the agents.
- Operational constraints are intended to be enforced outside the agent's reasoning process.
- Intelligence, execution, and safety enforcement should remain independently testable.

MCP provides the interaction boundary; it does not, by itself, guarantee system safety.

These boundaries apply to the initial MVP and may evolve as the research architecture develops.

## Setup

### 1. Install uv

See the [uv installation documentation](https://docs.astral.sh/uv/getting-started/installation/).

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Create the Virtual Environment

```bash
uv venv --python 3.14 --prompt emergence-foundry
```

### 3. Install Dependencies

```bash
uv sync
```

### 4. Install Ollama and Pull a Model

The agent runs an open model locally through [Ollama](https://ollama.com/download).

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
```

Any Ollama model that supports tool calling works; set `OLLAMA_MODEL` in `.env` to switch (e.g. `qwen2.5:7b`).

### 5. Configure Settings

```bash
cp .env.example .env
```

Populate `.env` with the required API keys and configuration values. No API keys are needed to run the MVP locally.

Never commit credentials, API keys, or sensitive configuration values to version control.

## Activation

```bash
# macOS / Linux
source .venv/bin/activate

# Windows Command Prompt
.venv\Scripts\activate.bat

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Alternatively, prefix commands with `uv run` to execute them without manually activating the virtual environment.

## Running

Make sure Ollama is running, then start the MCP server and the UI in two terminals:

```bash
# Terminal 1: MCP server (owns the simulated world) at http://127.0.0.1:8000/mcp
uv run python -m emergence_foundry.mcp_server

# Terminal 2: Streamlit chat UI at http://localhost:8501
uv run streamlit run src/emergence_foundry/ui/app.py
```

Instead of the UI, you can chat with the operator agent in a terminal:

```bash
uv run python -m emergence_foundry.agents.operator
```

The read-only conversational agent (`emergence_foundry.agents.chat`) is not implemented yet.

```bash
# Tests
uv run pytest

# Lint
uv run ruff check .
```

## Research Documentation

The `project-site/` directory contains the Quarto-based research and engineering documentation for Emergence Foundry.

Documentation may include:

- Research questions and hypotheses
- Theoretical foundations and literature reviews
- System architecture and design decisions
- Technology evaluations
- Experimental methodologies
- Benchmarking and evaluation results
- Engineering notes and lessons learned
- Technical articles and research papers

See [Project Site Documentation](project-site/README.md) for additional information.



