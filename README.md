# AI Business Pilot

AI Business Pilot helps a business analyst answer questions that span sales
data and project work. In one conversation, the analyst can look up a pricing
proposal, estimate its impact using historical sales, and draft a follow-up
issue for review. The prototype combines fictional business data in DuckDB
with proposals and issue status from a configured Linear workspace.

![Streamlit app showing a business answer and a sidebar with saved conversations](artifacts/streamlit-overview.png)

## Example: evaluating a price increase

> How would the proposed Headphones price increase affect revenue and gross profit?

1. The planner decides which sources to consult. A question about the
   proposal's status needs Linear. Estimating its financial impact also needs
   DuckDB for quantities sold, current price, and unit cost.
2. The analyst retrieves the proposal and runs a read-only SQL query to
   calculate the baseline and projected results. In the demo, a 5% price
   increase raises gross profit from $2,800 to $3,100 if demand holds. With a
   10% drop in units sold, projected gross profit falls to $2,790.
3. The reporter explains the results and assumptions. **Latest run activity**
   in Streamlit shows the selected source and the tool calls behind the answer.
4. If asked for a follow-up issue to monitor demand, the app can save a
   draft and pause for review. An explicit approval authorizes creation of
   the reviewed draft, and the app checks the result in Linear.

The bundled sales data is fictional and amounts are in USD. The pricing
proposal and its assumptions can be reproduced in a demo Linear workspace.
[Pricing walkthrough](docs/ACCEPTANCE.md#set-up-the-pricing-example)

## How the app is built

- **Local model and workflow.** Ollama runs the model. LangChain handles model
  calls and the analyst's tool loop. LangGraph routes requests, saves workflow
  state, and pauses for human approval.
- **Data access.** Model Context Protocol (MCP) connects the app to a local
  DuckDB server and the remote Linear service. Application code validates
  generated SQL and makes Linear write tools available only during an approved
  resume. [Implemented guardrails](docs/ARCHITECTURE.md#implemented-guardrails)
- **Conversation history.** Streamlit stores conversations and pending drafts
  locally in SQLite. A follow-up such as “Which scenario was best?” can use
  earlier context to identify the scenario while querying current source data.

## Run the demo

With Python 3.13 or later, uv, and Ollama installed, start Ollama and run these
commands from the repository root.

```powershell
uv sync
ollama pull qwen3:4b-instruct
uv run python scripts/seed_database.py
```

Create `.env` from `.env.example` if needed and set `LINEAR_API_KEY`. The app
opens a Linear read connection for every question, including DuckDB-only
questions. Approving an issue also requires a separate Linear write credential
and endpoint. [Linear configuration](docs/DEVELOPMENT.md#linear-configuration)

```powershell
uv run streamlit run streamlit_app.py
```

Open the local URL and ask “What are the category, price, and unit cost of
Headphones?” The seeded product is in Electronics, priced at $150 with an
$80 unit cost. The automated test suite runs without live services.
[Development checks](docs/DEVELOPMENT.md#run-automated-checks)

## Explore the project

| Guide | What it covers |
|---|---|
| [Manual acceptance](docs/ACCEPTANCE.md) | Pricing prompts, expected results, and screenshots of issue approval and conversation recovery. |
| [Architecture](docs/ARCHITECTURE.md) | Data flow, evidence, read/write boundaries, and source code entry points. |
| [LangChain and LangGraph](docs/LANGCHAIN_LANGGRAPH_GUIDE.md) | What each framework does, using the pricing question and issue workflow. |
| [Development](docs/DEVELOPMENT.md) | Setup, automated tests, integration checks, and troubleshooting. |

The workflow starts in [graph/builder.py](src/ai_business_pilot/graph/builder.py).
The [DuckDB tool server](mcp_servers/duckdb_server.py) serves the local database,
and [streamlit_app.py](streamlit_app.py) renders chat, activity, and draft review.

## Project scope

This is a single-user development prototype. Conversation state and explicit
preferences live in local SQLite databases. A shared deployment would need
authentication, per-user authorization, managed secrets, durable audit logging,
request and concurrency limits, and operational monitoring.
