# Manual acceptance

Use this walkthrough to verify the pricing answer, the decision to create a
Linear issue, and recovery after refreshing the app. It uses fictional sales
data, the local Ollama model, and a real Linear workspace. You can follow the
screenshots and expected results here to review the flow without running it.

When running the demo, open **Latest run activity** after each prompt.
Compare the selected source, action, and tool calls with the expected behavior.
Answer wording may vary. The calculated figures and saved outcomes are the
checks that matter. Full tool results are stored in the graph checkpoint,
the saved state for that conversation.

## Set up the pricing example

1. Seed DuckDB, configure Linear, and launch Streamlit using
   [Run the app](DEVELOPMENT.md#run-the-app).
2. In a demo Linear team, use an existing test issue or create one titled
   **Electronics Pricing Optimization**. Give it a status and put these
   assumptions in the description. Raise the Headphones price by 5%, keep
   unit cost constant, and compare unchanged demand with 5% and 10% drops
   in units sold. Set `LINEAR_DEMO_ISSUE_TITLE` to that issue's exact title
   if running the live scripts.
3. Start a **New conversation** in Streamlit. Keep the same conversation for
   the follow-up and approval checks. The approval step requires a Linear
   write credential and can create a real issue in the configured workspace.

## Confirm source routing

| Ask | Expected result |
|---|---|
| “Does Headphones exist in the product data? What are its category, price, and unit cost?” | Route `duckdb`, action `none`. Headphones is in Electronics, with a price of $150 and unit cost of $80. If the first lookup returns zero rows, check that the analyst corrects its query. |
| “Does a product named Noise-Cancelling Speaker exist in the product data?” | Route `duckdb`, action `none`. The analyst checks the product identifier or available names before concluding the product is absent. |
| “What is the current status and proposed change in Electronics Pricing Optimization?” | Route `linear`, action `none`. The issue lookup supplies the status and proposal. Tool activity shows only Linear calls. |

## Pricing analysis

> Using all historical Headphones orders, what are baseline revenue and gross
> profit, and how would each demand scenario in Electronics Pricing
> Optimization change those figures?

Expect route `both`, action `none`, and calls to both sources. Linear supplies
the scenario assumptions. The seeded data has 40 historical units sold at
$150 each and a unit cost of $80. A 5% increase makes the proposed price
$157.50. DuckDB should calculate revenue as units sold times price, and gross
profit as units sold times the difference between price and unit cost.
Compare the answer with these figures in USD.

| Scenario | Revenue | Gross profit |
|---|---:|---:|
| Baseline | $6,000 | $2,800 |
| Price increase, unchanged demand | $6,300 | $3,100 |
| Price increase, 5% lower demand | $5,985 | $2,945 |
| Price increase, 10% lower demand | $5,670 | $2,790 |

In the same conversation, ask “Which scenario has the highest gross profit,
and how much higher is it than the baseline?” The answer should identify
unchanged demand and a $300 increase. Check that the run retrieves source
facts again and calculates the difference in DuckDB.

![Streamlit answering a pricing question using both source systems](../artifacts/cross-system-analysis.png)

## Review a Linear draft

> Check Linear for an issue covering post-launch monitoring of the Headphones
> price increase. If none exists, propose a Linear issue that includes the
> DuckDB pricing findings and tracks demand, revenue, and gross profit.

- Check for route `both` and action `draft_issue`. If an equivalent issue
  already exists, use a distinct demo task to exercise the approval flow.
- When the draft appears, refresh and reopen the same conversation. Confirm
  that the review panel still shows the draft and supporting evidence. Click
  **Reject** and verify that the decision is saved and no issue was created.
- Repeat with a distinct demo task. Review the title, description, and priority.
  Check that the team matches `LINEAR_DEFAULT_TEAM`. Click **Approve and create**.
  Open the verified issue in Linear using its link or displayed reference.
  Compare the title, team, priority, and description with the draft. The
  description also includes the supporting evidence and request ID. The run
  should report `created_verified`. Refresh the conversation and check that
  it still shows the same issue. If a run offers **Retry approved action**
  after an error, verify that resuming can complete without creating a
  second issue.

![Streamlit review panel showing a draft and Approve and Reject buttons](../artifacts/pending-approval.png)

![Demo issue in Linear after approval](../artifacts/linear-issue-created-after-human-approval.png)

## Verify saved state

Copy the approved conversation's thread ID from Streamlit. Run the following
commands with that ID in place of `THREAD_ID`.

```powershell
uv run python scripts/verify_issue_persistence.py checkpoint THREAD_ID
uv run python scripts/verify_issue_persistence.py conversation THREAD_ID
uv run python scripts/verify_issue_persistence.py memory THREAD_ID
```

| Command | What it checks |
|---|---|
| `checkpoint` | SQLite holds the approval and verified issue reference. This check can run without MCP. |
| `conversation` | A follow-up in the original thread uses the saved context to identify the created issue. |
| `memory` | The script explicitly saves the creation event and confirms a new thread can retrieve it for the same demo user. |

![A reopened Streamlit conversation answering a follow-up about a previous proposal](../artifacts/conversation-persistence-across-restarts.png)

A run passes when the route, action, tool results, approval state, and
persisted outcome support the answer. When a check fails, start with the first
mismatch. The direct-graph comparison can help determine whether it occurs in
both graph entry points or only through Streamlit.
[Development checks](DEVELOPMENT.md#check-the-live-integrations)
