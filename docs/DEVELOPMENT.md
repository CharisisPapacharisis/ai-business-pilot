# Development

This is the practical runbook for restoring, running, testing, and debugging
AI Business Pilot. Read [ARCHITECTURE.md](ARCHITECTURE.md) for design boundaries
and [ACCEPTANCE.md](ACCEPTANCE.md) for ordered live verification.

Run all commands from the repository root.

## Restore the project

```powershell
uv sync
ollama pull qwen3:4b-instruct
uv run python scripts/seed_database.py
Copy-Item .env.example .env
```

If Ollama is not already a service, keep `ollama serve` running in another
terminal. Replace placeholders in `.env` as needed:

| Setting | Purpose |
|---|---|
| `LINEAR_API_KEY` | Credential for read-only analysis. |
| `LINEAR_READ_MCP_URL` | Optional; defaults to Linear's read-only MCP endpoint. |
| `LINEAR_WRITE_API_KEY` | Separate opt-in credential for approved writes. |
| `LINEAR_WRITE_MCP_URL` | Full Linear MCP endpoint used only after approval. |
| `LINEAR_DEFAULT_TEAM` | Team for an approved demo issue. |
| `LINEAR_DEMO_ISSUE_TITLE` | Existing proposal used by live examples. |
| `DEMO_PRODUCT_NAME` | Seeded product corresponding to that proposal. |
| `AI_PILOT_RUN_TIMEOUT_SECONDS` | Optional UI operation timeout; default 600. |

The DuckDB fixture is portable and recreated by the seed script. Linear data
belongs to your workspace and is never bundled. To run pricing examples, point
the fixture settings at an issue whose description contains a proposed change
and demand scenarios. Automated tests use mocked Linear records.

## Everyday commands

```powershell
make ui       # start Streamlit
make test     # deterministic pytest suite
make lint     # Ruff lint and format checks
make check    # lint plus tests
make fix      # safe lint fixes and formatting
make seed     # recreate DuckDB data
make mcp-dev  # inspect the DuckDB MCP server interactively
```

Direct equivalents are available when `make` is unavailable:

```powershell
uv run streamlit run streamlit_app.py
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run python scripts/seed_database.py
uv run mcp dev mcp_servers/duckdb_server.py
```

## Testing layers

The fast suite must not require Ollama, Linear, network access, or a live MCP
process:

```powershell
uv run pytest -q
uv run pytest tests/test_sql_guard.py -v
uv run pytest tests/test_approval.py -v
```

It covers SQL safety, routing, composed tools, memory namespacing, evidence,
approval, persistence, the UI runtime, and seeded aggregates. When changing a
deterministic boundary, update its test in the same change.

Scripts under `scripts/` are live integration checks:

| Script | Use it to verify |
|---|---|
| `check_mcp.py` | DuckDB, Linear read, or Linear write discovery/connectivity. |
| `check_graph.py` | Planner, selected analyst, and reporter together. |
| `check_numerical_grounding.py` | Scenario figures appear in evidence and the answer. |
| `compare_graph_entrypoints.py` | Direct graph behavior versus the UI runtime. |
| `demo_thread_checkpointing.py` | Follow-up context in one persisted thread. |
| `demo_long_term_memory.py` | Explicit memory shared across a user's threads. |
| `check_approval_workflow.py` | Standalone pause, decision, write, and verification. |
| `check_issue_workflow.py` | Full analysis-to-approved-issue workflow. |
| `verify_issue_persistence.py` | Saved action, conversation, or memory claims. |

For agent behavior, inspect the route, action, tool calls, arguments, evidence,
interrupt, and final result. Fluent prose by itself is not a passing test.

## Working on data and tools

The local DuckDB MCP server is launched by the adapter. Running it directly
appears idle because a stdio server waits for protocol messages.

```powershell
uv run python scripts/check_mcp.py duckdb
uv run python scripts/check_mcp.py linear-read
uv run python scripts/check_mcp.py linear-write
```

The write check reports the advertised issue creation tool (`CreateIssue` or
`save_issue`) through tool discovery alone. Normal graph analysis runs with
read-only tools.

`services/sql_guard.py` allows one `SELECT` over approved tables and functions.
It rejects writes, CTEs, subqueries, unions, external qualified tables, and
unknown functions. Change the guard and `tests/test_sql_guard.py` together.

`linear_find_issue` deliberately searches first and retrieves only a real
result ID. Preserve this composed-tool boundary rather than exposing raw
search/retrieve calls to the analyst.

## Persistence and memory

Checkpointing, long-term memory, and the UI catalog are different stores:

| Store | Identity | Content |
|---|---|---|
| `graph_checkpoints.sqlite` | `thread_id` | Graph state, evidence, conversation, interrupts. |
| `business_memory.sqlite` | `user_id` | Explicit preferences, rules, and terminology. |
| `ui_threads.sqlite` | `thread_id` | Sidebar title, ordering, and display status. |

Useful demonstrations:

```powershell
uv run python scripts/demo_thread_checkpointing.py
uv run python scripts/seed_business_memory.py
uv run python scripts/demo_long_term_memory.py
```

Never treat remembered prices, sales, calculations, or issue statuses as
current. Retrieve them again. Do not separately delete SQLite `-wal` or `-shm`
sidecars while the application is running.

## Approval and Linear writes

The complete sequence is:

```text
fresh evidence -> validated frozen draft -> checkpointed interrupt
-> human decision -> exact-title duplicate check -> create -> verify
```

Try the standalone workflow:

```powershell
uv run python scripts/check_approval_workflow.py start
uv run python scripts/check_approval_workflow.py resume
```

Or the integrated workflow:

```powershell
uv run python scripts/check_issue_workflow.py start
uv run python scripts/check_issue_workflow.py resume
```

Rejection performs no write. Approval uses the displayed fields to create the
issue. The workflow supports `CreateIssue` and the creation mode of `save_issue`,
which omits `id`. It checks the unique title before every attempt and verifies
the returned issue afterward.

## Troubleshooting

| Symptom | Check |
|---|---|
| MCP server appears to hang | A stdio server is waiting normally; use `check_mcp.py` or `mcp dev`. |
| Linear initialization fails | Verify the API key, URL, network, and endpoint permissions. |
| Live example finds no issue | Set `LINEAR_DEMO_ISSUE_TITLE` to an issue in your workspace. |
| Agent repeats a failed call | Inspect arguments; exact repeats are intentionally blocked. |
| Agent claims an entity is absent | Confirm it corrected the query after `UNVERIFIED_EMPTY_RESULT`. |
| Numerical answer is unsupported | Run `check_numerical_grounding.py`; calculations must occur in DuckDB. |
| UI and direct graph differ | Run `compare_graph_entrypoints.py` with the exact analysis question. |
| Approval disappeared | Reopen the same `thread_id` and inspect the saved graph interrupt. |
| SQLite is locked | Stop other app/script processes using the same local database. |
| Run times out | Check Ollama and MCP latency before increasing the configured timeout. |

## Definition of done

- `make check` passes.
- New deterministic behavior has focused pytest coverage.
- Relevant live integration checks pass when external behavior changed.
- [ACCEPTANCE.md](ACCEPTANCE.md) passes for routing, prompts, tools, memory,
  persistence, approval, or UI changes.
- Secrets and generated storage remain untracked.
- Architecture or runbook documentation changes only when its contract changed.
