# Development

Use this guide to run the app locally, check a code change, or diagnose an
integration. Run the commands from the repository root.

To run the app, you need Python 3.13 or later, [uv](https://docs.astral.sh/uv/),
[Ollama](https://ollama.com/), and a Linear workspace with MCP access. A Linear
read credential is enough to try the analysis workflow. Set up write access
when you are ready to test issue creation in a demo team.

## Run the app

1. Start the Ollama service or run `ollama serve` in a separate terminal.
2. Install dependencies, pull the model, and create the fictional DuckDB
   data. Rerunning the seed script replaces the three demo tables.

   ```powershell
   uv sync
   ollama pull qwen3:4b-instruct
   uv run python scripts/seed_database.py
   ```

3. If there is no `.env` file, copy the example and fill in the Linear read
   credential. The UI initializes both sources when it runs a question, even
   when the planner only needs DuckDB.

   ```powershell
   Copy-Item .env.example .env
   ```

4. Start Streamlit and open the local URL it prints.

   ```powershell
   uv run streamlit run streamlit_app.py
   ```

5. Ask “What are the category, price, and unit cost of Headphones?” Expect
   Electronics, $150, and $80. Open **Latest run activity** to confirm the
   app selected DuckDB. For the cross-system demo and issue review, continue
   with the [manual acceptance walkthrough](ACCEPTANCE.md).

### Linear configuration

| Setting | Purpose |
|---|---|
| `LINEAR_API_KEY` | Credential for the read-only MCP connection. |
| `LINEAR_READ_MCP_URL` | Optional override for the read endpoint configured in the app. |
| `LINEAR_WRITE_API_KEY`, `LINEAR_WRITE_MCP_URL` | Separate write connection used when approving issue creation. |
| `LINEAR_DEFAULT_TEAM` | Target team for drafts in the app and demo scripts. |
| `LINEAR_DEMO_ISSUE_TITLE`, `DEMO_PRODUCT_NAME` | Existing Linear proposal and corresponding DuckDB product used by live demo scripts. |
| `AI_PILOT_RUN_TIMEOUT_SECONDS` | Optional timeout per UI graph operation. Defaults to 600 seconds. |

Create or choose the pricing issue in Linear before running the
[pricing walkthrough](ACCEPTANCE.md#pricing-analysis). The repo ships the
DuckDB seed, and the walkthrough supplies the example proposal assumptions.

## Run automated checks

The automated suite uses mocked external services and needs no running
Ollama, Linear connection, or MCP server. Seed DuckDB first to include the
database tests. Run `make check` or use the commands directly.

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```

For a focused check, run `uv run pytest tests/test_sql_guard.py -v` for SQL
validation or `uv run pytest tests/test_approval.py -v` for the write path.
Use the live walkthrough when changing prompts, tool behavior, routing, or the
UI's approval and persistence flow. [Manual acceptance](ACCEPTANCE.md)

Run `make fix` to apply Ruff's automatic fixes and formatting.
Run `make mcp-dev` or `uv run mcp dev mcp_servers/duckdb_server.py` to inspect
the local MCP tools interactively.

## Check the live integrations

```powershell
uv run python scripts/check_mcp.py duckdb
uv run python scripts/check_mcp.py linear-read
uv run python scripts/check_mcp.py linear-write
```

These checks discover the tools each service exposes. The Linear write
check looks for `CreateIssue` or `save_issue` without creating an issue. The
DuckDB server uses standard input/output for MCP and waits for protocol
messages if started directly.

| Script in `scripts/` | Use it to |
|---|---|
| `check_graph.py` | Run the planner, analyst, and reporter together. |
| `check_numerical_grounding.py` | Check the default Headphones scenario figures against tool evidence and the answer. |
| `compare_graph_entrypoints.py "YOUR QUESTION"` | Compare an analysis prompt through the direct graph and the UI runtime. |
| `demo_thread_checkpointing.py` | Run a follow-up in the same saved conversation. |
| `seed_business_memory.py`, `demo_long_term_memory.py` | Seed explicit preferences and demonstrate memory across threads. |
| `check_approval_workflow.py` | Test approval using a fixed demo draft. |
| `check_issue_workflow.py` | Run analysis and draft an issue from the findings. |
| `verify_issue_persistence.py` | Inspect an approved result and exercise same-thread and cross-thread persistence. |

To test approval in isolation, start with the fixed demo draft and replace
`THREAD_ID` with the ID printed after the pause.

```powershell
uv run python scripts/check_approval_workflow.py start
uv run python scripts/check_approval_workflow.py resume THREAD_ID
```

Use the same `start` and `resume` commands with `check_issue_workflow.py` to
generate a draft from model analysis. Review the draft before selecting a
decision. Approval can create a real issue in the configured workspace.

## Troubleshooting

| Symptom | Check |
|---|---|
| Linear connection fails | Check the credential, endpoint, and network with the matching `check_mcp.py` command. |
| Pricing issue is missing | Use the actual issue title in the UI prompt and set `LINEAR_DEMO_ISSUE_TITLE` for the live scripts. |
| A tool retry is blocked | Check the arguments against the first call. The analyst can retry with a corrected query. |
| An entity is reported missing | Inspect the tool calls for a corrected lookup after `UNVERIFIED_EMPTY_RESULT`. |
| A number has no supporting result | Run `check_numerical_grounding.py` with the default demo assumptions and inspect the DuckDB evidence. |
| A draft is missing after refresh | Reopen the original conversation and check its thread ID. |
| SQLite is locked | Close other app or script processes using the database. Keep its `-wal` and `-shm` files with the database while it is open. |
| A run times out | Check Ollama and MCP latency before increasing the timeout. |
