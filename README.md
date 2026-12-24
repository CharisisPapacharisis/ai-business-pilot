# AI Business Pilot

AI Business Pilot helps a business analyst turn a proposal into a decision
they can explain and a follow-up their team can act on. In one conversation,
the analyst can find a proposal in Linear, estimate its impact using sales
data in DuckDB, and review a follow-up issue before it is created.

![Streamlit app showing a business answer and a sidebar with saved conversations](artifacts/streamlit-overview.png)

## Why it matters

A pricing proposal can sit in a project tracker while the sales and cost data
needed to evaluate it live in a separate system. The analyst has to match the
proposal to the right product, carry the assumptions into a calculation, and
document the result for the team. AI Business Pilot brings those steps into
one workflow. The answer identifies the assumptions, the run activity shows
the tool calls behind it, and the analyst decides whether to create a
follow-up issue.

## A pricing decision in practice

> How would the proposed Headphones price increase affect revenue and gross profit?

Linear supplies the proposed 5% price increase and the demand scenarios.
DuckDB supplies the historical units sold, current price, and unit cost.
The app uses those inputs to calculate a baseline and compare scenarios.

| Scenario | Revenue | Gross profit |
|---|---:|---:|
| Historical baseline | $6,000 | $2,800 |
| 5% higher price, unchanged unit sales | $6,300 | $3,100 |
| 5% higher price, 10% fewer units sold | $5,670 | $2,790 |

With unit sales unchanged, the increase adds $300 in gross profit. If unit
sales fall by 10%, gross profit dips $10 below the baseline. That sensitivity
gives the team a reason to track demand alongside revenue and gross profit
after a price change.

The figures use fictional sales data in USD and hold unit cost constant.
Demand changes are scenario inputs. The walkthrough includes a 5% drop in
unit sales and the expected figures for all scenarios.
[Pricing walkthrough](docs/ACCEPTANCE.md#pricing-analysis)

## What the prototype demonstrates

- **Answers backed by source data.** The app chooses Linear, DuckDB, or both
  for each question. DuckDB performs the calculations using validated,
  read-only SQL. In Streamlit, **Latest run activity** shows the route and
  tool calls used to investigate the question.
- **Human approval for external changes.** The app can draft a Linear issue
  with the pricing findings and save it for review. The analyst can approve
  or reject it after reopening the conversation. After approval, the app
  creates or reuses a matching issue and verifies the result in Linear.
- **Follow-up questions that retain context.** Ask “Which scenario had the
  highest gross profit?” in the same conversation. Saved context identifies
  the proposal, and the app queries the sources again for the relevant facts.

Streamlit provides the interface and Ollama runs the model locally. LangChain
handles model calls and the tool loop. LangGraph manages routing, saved
workflow state, and approval. Model Context Protocol (MCP) connects the app
to local DuckDB and remote Linear. [Architecture](docs/ARCHITECTURE.md)

## Explore the project

| If you want to… | Start here |
|---|---|
| See the demo and how to verify it | [Manual acceptance](docs/ACCEPTANCE.md) covers pricing, draft review, and conversation recovery, with screenshots and expected results. |
| Review the design and code | [Architecture](docs/ARCHITECTURE.md) maps data flow, access controls, and source files. |
| Understand the framework choices | [LangChain and LangGraph](docs/LANGCHAIN_LANGGRAPH_GUIDE.md) follows one request from model calls to approval. |
| Run or modify the app | [Development](docs/DEVELOPMENT.md) covers setup, tests, live integration checks, and troubleshooting. |

## Project scope

AI Business Pilot is a single-user prototype with local conversation storage
and a connection to a configured Linear workspace. A shared deployment would
require authentication, per-user authorization, managed secrets, durable audit
logging, request and concurrency limits, and operational monitoring.
