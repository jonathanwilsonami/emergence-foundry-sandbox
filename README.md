
# Emergence Foundry

**The experimental research, engineering, and technology development platform of Emergence Laboratory.**

*Adaptive Intelligence · Living Digital Twins · Simulation Optimization · Safe Autonomy*

## Overview

Emergence Foundry is a modular platform for studying adaptive intelligent systems: systems that must decide what to observe, what to compute, and when they know enough to act. It holds the controlled environments, predictive models, decision methods, experiment harness and documentation used to investigate those questions, plus open-ended agent demonstrations kept apart from the deterministic experiments.

The aim is a reproducible scientific instrument that grows one justified capability at a time, not a finished framework.

## Research Direction

**Research program:** Architecting Safe, Adaptive Intelligence for Complex Autonomous Systems.

> How can intelligent systems determine what they need to know, what they need to compute, and when they know enough to safely act under uncertainty and real-time computational constraints?

**Candidate dissertation question (provisional):** How can an autonomous system decide, within a fixed real-time computing budget and at a specified statistical confidence, whether a proposed change to its own behavior satisfies operational safety constraints, given limited rollout evidence from an imperfect world model?

**Strategy: digital first.** Experiments begin in simulated and software environments, where ground truth, repetition and controlled perturbation are cheap. Robotics and physical cyber-physical systems come later. Building physical lab infrastructure must not hold up the first experiments.

Eight candidate research questions (RQ1–RQ8) cover deadline-aware budget allocation, multi-fidelity simulation, simulation reuse, risk-aware allocation, information acquisition, model-error-aware runtime assurance, sequential stopping, and multi-agent adaptation. **RQ1** (deadline-aware computing budget allocation) is the first experimental entry point. **RQ4** (risk-aware simulation allocation for safe adaptation) is the provisional primary dissertation candidate. All are provisional, pending literature review and advisor feedback. See [Research Direction](project-site/research/direction.qmd).

## Experimental Environments

| Term | Meaning | Status |
|---|---|---|
| **Emergence Laboratory** | The overarching independent research organization. | — |
| **Emergence Foundry** | This repository: the platform where environments, models, methods and experiments are built. | Active |
| **Digital Emergence MicroWorld** | Controlled software environments for experiments. The first is the SimPy item-collection grid world. | First environment implemented |
| **Physical Emergence MicroWorld** | Instrumented physical testbeds (robots, sensors, equipment). | Planned (Phase 6) |
| **Operational environment** | The system that actually executes actions and produces outcomes: the "real" world for an experiment, even when it is itself a simulation. | Implemented (grid world) |
| **Predictive world model** | A model used to estimate the consequences of hypothetical decisions without changing operational state. | Implemented as isolated simulator copies with identical structure |
| **Living digital twin** | A predictive model that is continuously synchronized with, and validated against, its operational system. | **Not implemented** (Phase 4) |

The current predictive model is a copy of the operational simulator built from a state snapshot. It is not a validated living digital twin: there is no ongoing synchronization, no model error, and no validation against the operational system.

## Research Capabilities

| Capability | Status |
|---|---|
| Discrete-event operational environment (SimPy grid world, optional item expiry) | Implemented |
| State snapshots and isolated predictive rollouts | Implemented |
| Scripted, LLM-free candidate policies | Implemented |
| Ranking and selection under a computing budget (equal allocation, OCBA) | Implemented (baselines) |
| Virtual compute clock with stochastic replication costs and deadlines | Implemented |
| Reproducible experiment manifests, seeding, common random numbers, provenance | Implemented |
| Optional probabilistic constraint with naive plug-in feasibility check | Implemented (baseline only, no confidence guarantee) |
| Cost-aware / deadline-aware allocation methods (RQ1 contributions) | Research to do |
| Multi-fidelity models, simulation reuse, learned or probabilistic world models | Planned |
| Model-error-aware runtime assurance, sequential stopping, abstention with guarantees | Planned |
| Synchronized living digital twin | Planned |
| Structured tracing across agents and MCP server (OpenTelemetry) | Planned (dependencies installed, not wired) |
| Read-only conversational agent | Planned |

## Current MVP Architecture

There are two separate paths into the same simulator code:

```mermaid
flowchart LR
  subgraph Demo["Agent demonstration (open-ended)"]
    UI[Streamlit UI] --> OP[Operator agent<br/>LangChain + Ollama]
    UI -->|get_state| MCP
    OP -->|MCP tools| MCP[MCP server<br/>move · pick · scan · get_state]
    MCP --> W[(Operational World<br/>SimPy, wall-clock time)]
  end
  subgraph Exp["Research harness (deterministic, no LLM)"]
    M[TOML manifest] --> H[Experiment runner]
    H --> OW[(Operational World<br/>own seed, simulated time)]
    OW -->|snapshot| R[Predictive rollouts<br/>isolated World copies]
    R --> A[Allocation methods<br/>equal · OCBA]
    A --> H
    H --> RES[results/ JSONL + summary + provenance]
  end
```

| Component | Package | What it does today |
|---|---|---|
| World simulator | `emergence_foundry.sim.world` | SimPy grid world: one robot, items appear at random and can expire. Snapshot and restore for predictive copies. |
| Policies and rollouts | `emergence_foundry.sim.policies`, `.rollout` | Scripted policies; `drive` runs a world under a policy; `rollout` evaluates a policy on an isolated copy. |
| Selection | `emergence_foundry.selection` | Allocators (equal, OCBA) and budgeted selection on a virtual compute clock. |
| Experiments | `emergence_foundry.experiments` | Manifest loading, the RQ1 benchmark, a CLI that writes results with provenance. |
| MCP server | `emergence_foundry.mcp_server` | Exposes `move`, `pick`, `scan`, `get_state` over streamable HTTP. Simulated time follows the wall clock; the world is not seeded. |
| Operator agent | `emergence_foundry.agents.operator` | LangChain `create_agent` tool-calling loop on a local Ollama model, acting only through MCP. |
| Observability | `emergence_foundry.observability` | Empty. LangSmith tracing of the agent works if enabled through environment variables; nothing else is traced. |
| User interface | `emergence_foundry.ui` | Streamlit chat with the operator agent plus a live world view read through MCP. |

The original design diagram, [agentic_cps_kernel_mvp.svg](project-site/images/design/agentic_cps_kernel_mvp.svg), also shows a read-only chat agent and OpenTelemetry spans from every component. Neither is implemented yet.

## Target Research Architecture

*This is the intended direction, not the current implementation.*

```mermaid
flowchart LR
  P[Proposal sources<br/>scripted · optimization · LLM · RL] -->|candidate behaviors| SO
  OE[(Operational environment)] -->|telemetry, state| SR[State representation<br/>snapshots · uncertainty · trace ids]
  SR -->|synchronize / validate| WM[World models<br/>DES · probabilistic · surrogate · multi-fidelity]
  WM -->|rollout evidence| SO[Simulation optimization<br/>budgeted allocation · stopping · reuse]
  SO -->|recommended change + evidence| RA[Runtime assurance<br/>hard constraints · risk estimate · accept / reject / abstain]
  RA -->|authorized action, via MCP| OE
  RA -->|fallback| OE
```

Each box is meant to be independently replaceable and testable. Runtime assurance is independent of whoever proposes a behavior. Hard constraints are deterministic and are never left to LLM reasoning alone. Simulation-derived confidence is evidence about a model, not a guarantee about the operational system. See [Architecture](project-site/research/architecture.qmd).

## Architectural Boundaries

**Core rule: MCP is the only door to the world for agents.**

- Agents observe and act on the operational environment only through MCP tools. They never import or call the simulator, and never mutate operational state directly.
- The experiment harness may use isolated simulators through explicit research interfaces (`World.snapshot`, `World.from_snapshot`, `rollout`). It never runs LLM agents.
- Predictive rollouts run on copies and must never change operational state; a test enforces this.
- Operational state lives in the environment, independent of agent memory.
- Deterministic authorization and hard safety constraints must be enforced outside agent reasoning. *Not yet implemented: today nothing outside the LLM limits what the operator agent does.*
- Intelligence, world modeling, optimization, execution and safety enforcement stay independently testable.
- Methods (allocators, stopping rules) depend on sample statistics, not on a particular AI framework.
- Complexity is added only when an experiment needs it.

MCP provides the interaction boundary; it does not, by itself, guarantee system safety.

## Repository Structure

```text
.
├── src/emergence_foundry/
│   ├── sim/            world.py (SimPy world), policies.py, rollout.py
│   ├── selection/      allocation.py (equal, OCBA), procedure.py (budgeted selection, compute clock)
│   ├── experiments/    manifest.py, rq1.py (benchmark), __main__.py (CLI)
│   ├── mcp_server/     server.py, __main__.py
│   ├── agents/         operator.py
│   ├── observability/  (empty)
│   └── ui/             app.py (Streamlit)
├── experiments/manifests/   rq1_smoke.toml, rq1_baseline.toml
├── tests/                   simulator, rollout, selection, experiment-harness tests
├── project-site/            Quarto research site (rendered into project-site/docs/)
└── results/                 experiment outputs (git-ignored, created on first run)
```

## Experimental Workflow

1. **Define:** copy a manifest in `experiments/manifests/` and set the environment, candidate policies, decision horizon, computing budgets, cost model, methods, oracle size and optional constraint. Each experiment's design belongs on a benchmark page in the Quarto site.
2. **Execute:** `uv run python -m emergence_foundry.experiments experiments/manifests/<file>.toml`
3. **Observe:** `results/<name>/<timestamp>/` holds `manifest.toml`, `run.json` (git commit, dirty flag, versions, timings), `states.jsonl`, `decisions.jsonl`, `summary.json` and `summary.md`.
4. **Evaluate:** the summary reports, per budget and method: probability of correct selection, probability of a good selection (within the indifference zone), regret ± standard error, replications, deadline misses, wasted compute and, with a constraint, abstention, unsafe acceptance and false rejection.
5. **Reproduce:** run the same manifest against the same commit. Outputs are identical apart from timestamps. The runner warns when the working tree has uncommitted changes, because that run cannot be tied to an exact commit.

## Development Roadmap

| Phase | Focus | Status |
|---|---|---|
| 1 | Reproducible experimental foundation: harness, policies, metrics, baselines | **In progress:** RQ1 harness and baselines done |
| 2 | Simulation optimization: deadline-aware, cost-aware allocation (RQ1, then RQ2/RQ7) | Next |
| 3 | Operational agentic intelligence: instrumented agent workflows, structured tracing, deterministic authorization at the MCP boundary | Planned |
| 4 | Living digital twins and runtime assurance: synchronization, model error, risk-aware adaptation (RQ4, RQ6, RQ7) | Planned |
| 5 | Distributed adaptive intelligence: heterogeneous models, multi-agent coordination (RQ8) | Planned |
| 6 | Physical MicroWorld: sensors, robots, physical safety mechanisms | Planned |

The roadmap will change as results come in. Details and exit criteria: [Roadmap](project-site/research/roadmap.qmd).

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

If you move or rename the project folder, recreate the environment (`rm -rf .venv && uv sync`). Scripts in `.venv/bin` keep the old absolute path.

### 4. Install Ollama and Pull a Model (agent demo only)

The research harness does not need an LLM. The agent demo runs an open model locally through [Ollama](https://ollama.com/download).

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.2
```

Any Ollama model that supports tool calling works; set `OLLAMA_MODEL` in `.env` to switch (e.g. `qwen2.5:7b`).

### 5. Configure Settings

```bash
cp .env.example .env
```

No API keys are needed to run the MVP or the experiments locally. Never commit credentials, API keys, or sensitive configuration values.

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

### Experiments (no LLM)

```bash
# Seconds: end-to-end check with the optional constraint switched on
uv run python -m emergence_foundry.experiments experiments/manifests/rq1_smoke.toml

# Minutes: RQ1 baseline (no_simulation vs. equal vs. OCBA across six budgets)
uv run python -m emergence_foundry.experiments experiments/manifests/rq1_baseline.toml
```

### Agent demonstration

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

The read-only conversational agent is not implemented yet.

## Testing

```bash
uv run python -m pytest
uv run ruff check .
```

## Configuration

| Setting | Where | Purpose |
|---|---|---|
| `OLLAMA_MODEL` | `.env` | Local model for the operator agent (default `llama3.2`) |
| `MCP_SERVER_URL` | `.env` | Where the agent and UI find the MCP server |
| `MCP_HOST`, `MCP_PORT` | environment | MCP server bind address (default `127.0.0.1:8000`) |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | `.env` | Optional LangSmith tracing of the agent |
| Experiment settings | `experiments/manifests/*.toml` | Everything an experiment needs; nothing is read from `.env` |

## Research Documentation

The [`project-site/`](project-site/README.md) directory is a Quarto website, published to GitHub Pages, and the home for detailed research material. This README stays a short entry point.

| Page | Contents |
|---|---|
| `research/direction.qmd` | Guiding question, candidate dissertation question, RQ1–RQ8 and their status, assumptions, open questions |
| `research/architecture.qmd` | Current architecture, observation-to-feedback lifecycle, target architecture, design decisions |
| `research/methodology.qmd` | Experimental methodology, metrics, reproducibility rules, experiment protocol template |
| `research/benchmarks/rq1-deadline-allocation.qmd` | Definition of the first benchmark |
| `research/results.qmd` | Results log: only results tied to a commit and manifest |
| `research/literature.qmd` | Literature review plan and reviewed sources |
| `research/engineering-notes.qmd` | Engineering observations and lessons learned |
| `research/roadmap.qmd` | Phased roadmap with exit criteria |
| `paper.qmd` | Working paper |
