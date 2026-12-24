# Architecture

AI Business Pilot connects two sources. DuckDB holds fictional customers,
products, orders, prices, and costs. Linear holds proposals and work-item
status. Ollama runs the language model locally. The model interprets
questions, requests tool calls, and summarizes findings. DuckDB runs the
calculations, and application code controls tool access, SQL execution, and
issue creation. This lets a reviewer trace a figure to a query result and a
Linear write to a saved approval decision.

![System diagram showing Streamlit, LangGraph, Ollama, SQLite, DuckDB, and Linear](../artifacts/system_architecture.png)

## Request flow

1. **Load context.** The app loads recent conversation history and explicit
   preferences. This helps resolve references such as “that proposal.”
2. **Plan.** The planner selects a source (`duckdb`, `linear`, or `both`) and
   an action (`none` or `draft_issue`).
3. **Investigate.** The selected analyst retrieves current data using tools
   for that route. The combined analyst can fetch pricing assumptions from
   Linear and calculate their financial impact in DuckDB.
4. **Report or draft.** Analysis-only questions go straight to reporting.
   An issue request can produce a validated draft and pause for a decision.
   Once the action finishes or is rejected, the reporter summarizes the
   evidence and outcome.

### Trace a reported number

For the Headphones example, follow the proposal lookup to see where the price
and demand assumptions came from, then find the DuckDB result that calculated
the baseline and projected gross profit. **Latest run activity** in Streamlit
shows the route and tool calls. The checkpoint stores the tool results.

The app saves tool results as `evidence` and stores the analyst's
interpretation in `analysis`. The reporter gets a bounded selection of the
results in `reporter_evidence`. This keeps the saved trace available for
inspection while giving calculation results and Linear lookups priority in
the model's context. The analyst prompt calls for a verification query that
returns the assumptions and calculated figures together. The reporter prompt
tells the model to copy the calculated figures from evidence.

![Latest run activity showing Linear lookups and read-only DuckDB calls](../artifacts/agent-mcp-tool-invocations.png)

## Implemented guardrails

| Control | What the application enforces |
|---|---|
| Validated routing | Pydantic constrains the planner's source and action to supported values. Each route runs an analyst with its own read-only tool set. |
| SQL validation | SQLGlot allows a single `SELECT` over approved tables and functions. It rejects nested queries, CTEs, and unions. The connection for generated SQL is read-only and disables external access. |
| Linear lookup | `linear_find_issue` searches by title or keywords before retrieving an issue ID from the results. It asks for a more specific query when the match is ambiguous. |
| Repeated tool calls | Middleware blocks identical requests within an analyst run and allows retries with corrected arguments. |
| Empty query results | Middleware marks zero-row SQL results as unverified. It asks the analyst to check the identifier before claiming an entity is absent, and the draft service can decline when the evidence still carries that warning. |
| Execution limits | Analyst middleware sets limits of 8 model calls and 10 tool calls per run. The Streamlit runtime also sets a graph recursion limit and an operation timeout. |
| Draft review | A Pydantic model validates the draft fields. LangGraph checkpoints the draft and pauses for a decision on the same thread. |
| Write access | Streamlit opens a separate Linear write adapter for an approved resume. The execution node independently checks that the saved decision is explicit approval. |
| Duplicate check and verification | The workflow checks for an exact title match before writing and can reuse a matching issue on retry. It retrieves the issue by ID when available or checks the exact title again to verify the result. This helps recover from a failed run after a write. |

### From reviewed draft to verified issue

The UI shows the title, description, team, priority, and supporting evidence.
Execution uses the saved draft to build the creation request, including the
evidence and request ID in the issue description. Rejection records the
decision without creating an issue. The duplicate check matches by title,
so a matching issue can be reused even when it came from an earlier run.
[Approval implementation](../src/ai_business_pilot/approval.py)

![Workflow diagram showing source routing, analysis, draft review, and reporting](../artifacts/analysis_graph.png)

## Local persistence

| SQLite database | What it holds |
|---|---|
| `storage/graph_checkpoints.sqlite` | Workflow state, conversation history, evidence, and pending approvals for each `thread_id`. |
| `storage/business_memory.sqlite` | Explicit preferences, terminology, and recorded events keyed by `user_id`. |
| `storage/ui_threads.sqlite` | Sidebar titles, ordering, and display status. |

History and memory provide context. The app retrieves changing facts such
as issue status and financial figures from the source systems on each
relevant turn.

Streamlit uses a single local user identity. The runtime opens async SQLite
and MCP resources for one operation, then closes them before Streamlit
renders the result. Opening a saved conversation reads SQLite without
connecting to MCP.

## Code entry points

| File | Start here for |
|---|---|
| [streamlit_app.py](../streamlit_app.py) and [ui/runtime.py](../src/ai_business_pilot/ui/runtime.py) | Chat, draft review, and resource lifecycle. |
| [graph/builder.py](../src/ai_business_pilot/graph/builder.py) and [graph/state.py](../src/ai_business_pilot/graph/state.py) | Node order, conditional branches, and workflow state. |
| [graph/nodes.py](../src/ai_business_pilot/graph/nodes.py) | Planning, route-specific agents, and reporting. |
| [mcp_tools.py](../src/ai_business_pilot/mcp_tools.py) and [duckdb_server.py](../mcp_servers/duckdb_server.py) | Linear lookup and the local DuckDB tool server. |
| [sql_guard.py](../services/sql_guard.py) | The allowed SQL subset for generated queries. |
| [graph/agent_safety.py](../src/ai_business_pilot/graph/agent_safety.py) and [evidence.py](../src/ai_business_pilot/evidence.py) | Call limits, retry and empty-result middleware, and trace compaction. |
| [approval.py](../src/ai_business_pilot/approval.py) and [graph/action_nodes.py](../src/ai_business_pilot/graph/action_nodes.py) | Draft and approval transitions, duplicate checks, and verification. |

The [analyst guardrail tests](../tests/test_agent_safety.py) cover corrected
retries, empty results, and evidence compaction. The
[approval tests](../tests/test_approval.py) cover pause and resume, blocking
execution without approval, and reuse of an existing issue.

For framework concepts, see the [LangChain and LangGraph guide](LANGCHAIN_LANGGRAPH_GUIDE.md).
For the live behavior, follow the [manual acceptance guide](ACCEPTANCE.md).
