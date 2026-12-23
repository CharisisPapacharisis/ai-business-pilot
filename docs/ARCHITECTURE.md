# Architecture

This document explains the current system and the decisions that matter when
changing it. For setup and commands, see [DEVELOPMENT.md](DEVELOPMENT.md). For
an end-to-end live check, see [ACCEPTANCE.md](ACCEPTANCE.md).

## System at a glance

AI Business Pilot answers business questions with current evidence from two
authoritative systems:

- **DuckDB** holds fictional customers, products, orders, revenue, and cost data.
- **Linear** holds proposals, decisions, initiatives, and work-item status.

The model interprets the request and synthesizes a response. Ordinary code
owns safety, authorization, persistence, and required tool sequences.

![System architecture showing Streamlit, LangGraph, Ollama, persistence, DuckDB and Linear](../artifacts/system_architecture.png)

*The system uses separate read and approved-write capabilities for Linear.*

## Request lifecycle

![LangGraph workflow from source selection through analysis, approval and reporting](../artifacts/analysis_graph.png)

1. The runtime loads explicit memories for the current `user_id`.
2. The planner independently selects an evidence source (`duckdb`, `linear`,
   or `both`) and an action (`none` or `draft_issue`).
3. One route-specific analyst calls only its allowed tools.
4. Tool results are saved as evidence; the analyst's interpretation is saved
   separately as findings.
5. Analysis requests go to the reporter. Action requests first create a
   validated draft and pause for human approval.
6. Only an approved resume opens Linear write tools. The workflow checks for
   duplicates, writes the frozen draft, and verifies the result.
7. The graph checkpoint saves the result and recent conversation history.

The internal LangChain analyst may loop between model and tools. The outer
LangGraph workflow controls which business stage runs next. These are separate
loops with separate limits.

## Important boundaries

### Evidence versus context

Conversation history resolves follow-ups such as "that proposal," and
long-term memory supplies preferences or internal terminology. Neither is
proof of a current price, calculation, or issue status. Each turn retrieves
required facts again from DuckDB or Linear.

Graph state keeps these concepts separate:

| Field | Meaning |
|---|---|
| `evidence` | Full normalized tool-result trace saved for inspection. |
| `reporter_evidence` | Bounded, source-balanced evidence sent to the model. |
| `analysis` | The selected analyst's interpretation. |
| `final_answer` | The reporter's user-facing synthesis. |
| `history` | Recent questions and final answers used only as context. |

Numerical conclusions must appear in DuckDB evidence. The reporter formats
verified results; it does not invent or recalculate them in prose.

![Streamlit showing a question about a Linear pricing proposal and historical product performance, with the app's reply](../artifacts/cross-system-analysis.png)

*A single question asks about both a Linear pricing proposal and historical product performance in DuckDB.*

![Streamlit tool activity showing Linear lookups and read-only DuckDB calls](../artifacts/agent-mcp-tool-invocations.png)

*The tool activity for the same question shows calls to both MCP integrations and the arguments used.*

### Read and write capabilities

Normal analysis is read-only. DuckDB opens read-only, SQL passes through an
allowlist, and the Linear analyst sees only a composed lookup tool. Linear
write credentials and tools exist only inside an approved action resume.

```text
model SQL -> SQLGlot validation -> read-only DuckDB

Linear title/keywords -> search -> real issue ID -> retrieve issue

validated draft -> interrupt -> approval -> duplicate check
                -> create -> retrieve and verify
```

The approved draft is frozen and is not regenerated after approval. A unique
request marker and exact-title lookup make a retry safe after an uncertain
remote response.

### Persistence

Three SQLite databases have deliberately different responsibilities:

| Database | Scope | Source of truth for |
|---|---|---|
| `graph_checkpoints.sqlite` | One `thread_id` | Graph state, messages, evidence, and interrupts. |
| `business_memory.sqlite` | One `user_id`, across threads | Explicit durable preferences and conventions. |
| `ui_threads.sqlite` | UI catalog | Conversation titles, ordering, and display status. |

Do not store changing business facts in long-term memory. SQLite `-wal` and
`-shm` files are live sidecars and should not be handled independently while
the application is running.

### Resource lifetime

Streamlit reruns its script after interactions, while MCP and async SQLite
resources are tied to an event loop. `ui/runtime.py` therefore opens resources
for one graph operation and closes them before returning. Merely rendering a
saved conversation does not open MCP connections.

## Guardrails

| Control | Purpose |
|---|---|
| SQLGlot allowlist | Reject writes, external data, and unsupported SQL before execution. |
| Route-specific tools | Reduce context and prevent irrelevant capabilities. |
| `linear_find_issue` | Enforce search-before-retrieve instead of trusting invented IDs. |
| Duplicate-call middleware | Stop identical tool calls while allowing corrected arguments. |
| Empty-result middleware | Prevent one bad query from becoming an absence claim. |
| Model, tool, and graph limits | Turn unproductive loops into explicit failures. |
| Pydantic models | Validate planner decisions and the exact issue draft. |
| LangGraph interrupt | Persist review and require an explicit human decision. |
| Isolated write adapter | Keep mutation capability out of analysis. |
| Duplicate check and verification | Make approved writes recoverable and auditable. |

The model is responsible for language interpretation, narrow tool selection,
drafting, and synthesis. It is not responsible for authorization, SQL safety,
route validation, persistence identity, duplicate prevention, or verification.

## Code map

Read these files in this order to regain context quickly:

1. `src/ai_business_pilot/graph/state.py` — state and runtime context.
2. `src/ai_business_pilot/graph/builder.py` — nodes, edges, routing, retries.
3. `src/ai_business_pilot/graph/nodes.py` — planning, analysts, and reporting.
4. `src/ai_business_pilot/graph/agent_safety.py` — tool/model middleware.
5. `src/ai_business_pilot/mcp_tools.py` — safer composed source tools.
6. `src/ai_business_pilot/approval.py` and `graph/action_nodes.py` — approval,
   execution, idempotency, and verification.
7. `src/ai_business_pilot/ui/runtime.py` — persistence and resource lifetime.
8. `tests/test_agent_safety.py` and `tests/test_approval.py` — small executable
   examples of the central safety boundaries.

## Design rules for future changes

- Put mandatory sequences and guarantees in code, not only in prompts.
- Retrieve changing facts from their source on every relevant turn.
- Keep full evidence for audit, but bound what enters model context.
- Keep read and write credentials, adapters, and graph stages separate.
- Validate immediately before a side effect and verify immediately after it.
- Extend a guardrail and its deterministic tests together.
- Treat this as a local prototype until authentication, authorization, secret
  management, audit logging, rate limits, concurrency controls, and production
  observability are added.
