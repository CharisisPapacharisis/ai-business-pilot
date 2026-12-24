# LangChain and LangGraph in AI Business Pilot

An AI agent can choose which tool to use next based on what it finds. A
multi-step application also needs rules for what happens next, what progress
to save, and when to wait for a person. LangGraph exists to manage that
workflow. It represents the steps and possible paths as a graph, carries
results between steps, and lets the application save progress and resume
later. Developers can see where the model makes a choice and where
application code enforces a rule.

In AI Business Pilot, LangChain connects to the local model and runs the
analyst's back-and-forth with tools. LangGraph uses the planner's decision to
choose an analyst, carries the findings to the reporter or draft step, and
saves a pending draft so the user can return and approve it later. The
analyst can adapt its investigation to what it finds, and the application
requires explicit approval before writing to Linear.

The app repeatedly uses three building blocks. A **chat model** receives
messages and returns text or requests to call tools. A **tool** is a callable
with named inputs, such as a Linear lookup that takes search terms. An
**agent** runs the model and its tools in a loop so each new result can inform
the next call. The analyst is one such agent inside the larger LangGraph
workflow.

## From a question to an answer

Consider a question from the demo.

> How would the proposed Headphones price increase affect gross profit?

| Stage | What the model returns | What happens next |
|---|---|---|
| Planner | A validated decision with `source="both"` and `action="none"`. | LangGraph selects the analyst with access to both Linear and DuckDB. |
| Analyst | Tool requests followed by findings. | LangChain runs each requested tool and gives the result back to the model. The app saves the returned evidence in graph state. |
| Reporter | A plain-language answer based on the findings and evidence. | The app saves the answer in the conversation. |

### How the planner and reporter call the model

The planner, analyst, and reporter share the same local chat model.
`ChatOllama` is the LangChain interface that sends messages to the model
running in Ollama. In the code, `await model.ainvoke(messages)` sends those
messages asynchronously and returns the model's reply.

The planner uses `with_structured_output(PlannerDecision)` because its reply
drives control flow. Pydantic validates two independent fields. `source`
chooses the analyst with DuckDB, Linear, or both. `action` determines whether
the graph goes to reporting or attempts to draft an issue after analysis.
Adding “propose a follow-up issue” can change the action to `draft_issue`
while leaving the source as `both`.

The reporter calls the chat model directly with instructions, analyst
findings, and a compact set of tool results. Its prompt asks it to distinguish
historical results from projections and use the figures returned by DuckDB.
[Model configuration](../src/ai_business_pilot/model.py) ·
[Planner, analyst, and reporter](../src/ai_business_pilot/graph/nodes.py)

## Inside the analyst's tool loop

The analyst uses LangChain's `create_agent`. Its next call can depend on what
the previous tool returned. For the pricing question, a typical run looks like
this.

1. The app sends the analyst's instructions, the question, and relevant
   conversation context to the model.
2. The model replies with a tool request, such as `linear_find_issue` with
   `query="Electronics Pricing Optimization"`. LangChain runs the tool and
   appends a tool message containing the proposal and its demand assumptions.
3. The model reads that result and requests DuckDB's schema and a read-only
   calculation. DuckDB returns the baseline and projected gross profits.
4. The model returns its findings. The app reads the agent's
   `result["messages"]` to capture requested tool names and arguments in
   `tool_calls`, tool responses in `evidence`, and the final analyst message
   in `analysis`. To verify a number in the report, look for the query result
   in `evidence`. [Analyst implementation](../src/ai_business_pilot/graph/nodes.py)

### How tools are exposed and checked

The app's `MCPAdapter` discovers tools over Model Context Protocol (MCP) from
the local DuckDB server and the remote Linear service. The app can wrap
several operations in a single LangChain tool. The `@tool` wrapper for
`linear_find_issue` accepts a title or keywords, searches Linear, and uses an
ID from the results to retrieve the issue. If several issues match and none
matches exactly, it asks for a more specific query.

Only the selected analyst runs, with tools for its route. Middleware can
intercept a request or result during the loop. It blocks repeated calls
with the same arguments and flags a zero-row query so the analyst can
check the identifier and try a corrected search. Call limits bound how long
the model can keep investigating. The DuckDB service checks the SQL
separately before execution.
[Linear lookup](../src/ai_business_pilot/mcp_tools.py) ·
[Analyst middleware](../src/ai_business_pilot/graph/agent_safety.py) ·
[Implemented guardrails](ARCHITECTURE.md#implemented-guardrails)

## How LangGraph chooses the next step

A **node** runs a stage, such as planning or reporting. **State** carries the
question, route, evidence, and draft between nodes. An **edge** connects two
stages. A conditional edge reads state to choose the next node.

The app builds a `StateGraph` with `BusinessState` for the working data and
`BusinessContext` for the local user identity. The memory node loads
conversation context and preferences, then always hands off to the planner.
The planner branches to the analyst for the selected route.

```python
workflow.add_edge("memory", "planner")
workflow.add_conditional_edges(
    "planner",
    route_question,
    {"duckdb": "duckdb", "linear": "linear", "both": "both"},
)
```

For the pricing question, the planner saves `route="both"` in state and
`route_question` selects the combined analyst. The tool loop runs inside
that node. Once it finishes, a second conditional edge reads the action
to choose reporting or drafting. If drafting finds that a new issue is
unnecessary, it sends the graph to the reporter. The builder's `compile()`
call makes the workflow runnable and attaches its persistence services.
[Graph wiring](../src/ai_business_pilot/graph/builder.py) ·
[State and context](../src/ai_business_pilot/graph/state.py)

## How conversations and preferences persist

| Where the value lives | Example and purpose |
|---|---|
| Graph state | The current question, evidence, and draft move between nodes. The checkpointer saves state and progress in SQLite. |
| Run configuration | `thread_id` selects the conversation checkpoint to load, extend, or resume. |
| Runtime context | `BusinessContext(user_id=...)` tells nodes which user's memory to load. |
| Long-term store | Explicit preferences, such as asking for concise reports, can carry across threads for the same user. |

When a user asks “Which scenario was best?” on the same thread, recent
history helps identify the pricing proposal. The analyst still retrieves
fresh source data and calculates the difference in DuckDB. Opening a saved
conversation only reads the checkpoint. Sending a question opens the
SQLite and read-side MCP connections for that operation.
[Streamlit runtime](../src/ai_business_pilot/ui/runtime.py)

## How a draft pauses and resumes

The approval node calls `interrupt(payload)` with a validated draft.
LangGraph saves where the workflow paused and returns the draft to
Streamlit. When the user decides, the UI resumes the same `thread_id` with
a LangGraph `Command`. This shortened example shows the inputs for a new
turn and a later rejection.

```python
config = {"configurable": {"thread_id": thread_id}}
context = BusinessContext(user_id=user_id)

await graph.ainvoke({"question": question}, config=config, context=context)
# Once a draft is awaiting review, resume the same thread.
await graph.ainvoke(
    Command(resume={"approved": False}), config=config, context=context
)
```

In the UI, each call runs with a graph built for that operation and the
same underlying checkpoint database. Resuming re-enters the approval node.
Rejection records the decision. For approval, the UI also opens the Linear
write adapter. The execution node checks the returned decision and searches
for an exact title match before submitting the reviewed draft. A separate
node verifies the result in Linear.
[Streamlit runtime](../src/ai_business_pilot/ui/runtime.py) ·
[Approval implementation](../src/ai_business_pilot/approval.py)

The [manual walkthrough](ACCEPTANCE.md) shows this flow from the pricing
question through approval and conversation recovery.
