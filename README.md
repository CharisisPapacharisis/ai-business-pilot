# AI Business Pilot

AI Business Pilot is a local-first prototype for evidence-based business
analysis. A local language model routes questions to fictional business data
in DuckDB, operational context in Linear, or both, then produces an answer
grounded in retrieved evidence. It can also prepare a Linear issue and create
it only after explicit human approval.

All bundled business data is fictional and monetary values are USD.

![Streamlit app with a conversation sidebar and an answer about a demo product](artifacts/streamlit-overview.png)

*Streamlit shows saved conversations alongside answers grounded in the demo data.*

## Start here

If you are returning after time away, use this path:

1. Read **How it works** below for the two-minute mental model.
2. Follow [Development](docs/DEVELOPMENT.md) to configure and run the project.
3. Read [Architecture](docs/ARCHITECTURE.md) before changing orchestration,
   evidence, memory, approval, or persistence.
4. Use the [LangChain and LangGraph refresher](docs/LANGCHAIN_LANGGRAPH_GUIDE.md)
   to revisit the framework concepts with examples from this project.
5. Run [Manual acceptance](docs/ACCEPTANCE.md) after behavior-level changes.


## How it works

```text
question
  -> load explicit user preferences
  -> plan evidence source (DuckDB, Linear, or both) and action intent
  -> retrieve current evidence with route-specific MCP tools
  -> report findings
  -> if requested: validate issue draft -> pause -> approve/reject
  -> if approved: duplicate check -> Linear write -> verification
```

The central design rule is that the model interprets and synthesizes, while
code owns guarantees. DuckDB SQL is allowlisted and read-only; Linear analysis
uses a read-only adapter; write tools are opened only while resuming an
approved, checkpointed action. Conversation history and memory provide context
but never replace fresh retrieval of changing facts.

## Capabilities

- Analyze customers, products, orders, revenue, and gross profit in DuckDB.
- Retrieve proposal, initiative, and work-item context from Linear.
- Route single-source and cross-system questions through LangGraph.
- Retain same-thread context and explicit user preferences across threads.
- Show tool activity and durable conversations in Streamlit.
- Pause issue creation for human review, then reject or safely create and
  verify the exact approved draft.

## Quick start

Prerequisites: Python 3.13+, [uv](https://docs.astral.sh/uv/),
[Ollama](https://ollama.com/), and Linear credentials for live Linear use.

From the repository root:

```powershell
uv sync
ollama pull qwen3:4b-instruct
uv run python scripts/seed_database.py
Copy-Item .env.example .env
```

Add your Linear configuration to `.env`, then start the application:

```powershell
make ui
```

On systems without `make`, run:

```powershell
uv run streamlit run streamlit_app.py
```

The DuckDB-only tests and fixture do not need Linear or Ollama. Full setup,
credential roles, checks, and troubleshooting are in
[Development](docs/DEVELOPMENT.md).

## Technology

Python 3.13, uv, Ollama, LangChain, LangGraph, MCP, DuckDB, SQLGlot, SQLite,
Streamlit, pytest, and Ruff.

## Repository map

```text
src/ai_business_pilot/graph/   orchestration, state, routing, guardrails
src/ai_business_pilot/ui/      graph runtime and conversation catalog
src/ai_business_pilot/         model, MCP, evidence, memory, approval
mcp_servers/                   local DuckDB MCP server
services/                      SQL safety boundary
streamlit_app.py               thin conversational UI
scripts/                       seed and live integration checks
tests/                         deterministic automated tests
docs/                          development, architecture, acceptance
storage/                       generated local databases (not source)
```

## Scope

This is a local development prototype, not a production service. Before a
deployment, add authenticated users, authorization, managed secrets, durable
audit records, request and concurrency limits, and production observability.
