# LangChain and LangGraph in AI Business Pilot

## Start with four building blocks

- **Model.** A language model receives messages, such as a question or
  instructions, and returns a message. The reply can contain text or a
  request to use a tool.
- **Tool.** A function the application can run, such as looking up a Linear
  issue. The model can ask for the tool by name and supply inputs. The
  application runs the function and returns its result to the model.
- **Agent.** A loop that lets the model use a result to decide whether to
  call another tool or finish with a finding.
- **Graph.** A workflow made of steps and connections. It carries information
  from step to step and follows rules that choose which step runs next.

LangChain supplies the interfaces for calling the model, exposing tools, and
running the agent loop. LangGraph runs the wider workflow, including routing
the question, saving progress, and pausing for human approval.

## Follow one question

Start with one question: “How would the proposed Headphones price change affect
gross profit?” The **planner** identifies which sources the question needs.
It selects `both` because Linear holds the proposed price change and DuckDB
holds the sales and cost data. The **analyst** is the agent that gathers
evidence from those sources. The **reporter** turns the evidence into the
answer the user sees. Asking to create a follow-up issue adds drafting and
approval steps to the workflow.

Think of the analyst as one step inside the larger workflow. LangChain gives
that step a way to ask the model what to investigate next. LangGraph decides
when to run the analyst, which analyst to use, and what happens after it
finishes. The planner and reporter can call the model through LangChain
without running an analyst loop.

## LangChain handles model and tool calls

| What you used | What it does here |
|---|---|
| `ChatOllama` and `ainvoke` | Send system instructions and task input to the local model asynchronously. The reporter uses a direct model call to synthesize evidence. |
| `with_structured_output(PlannerDecision)` | Ask for a decision with named fields Python can validate. Pydantic defines the fields and allowed values. An example result is `PlannerDecision(source="both", action="none")`. |
| `MCPAdapter` and `@tool` | Discover MCP tools and define application-level tools. `linear_find_issue` wraps search and retrieval so the model can supply a title or keywords and code resolves the ID. |
| `create_agent` | Run an investigation loop. The model requests a tool, receives its result as a tool message, and can call another tool before returning findings. Only the analyst selected for the route runs. |
| Middleware | Intercept tool calls and results. An identical SQL retry is blocked, a zero-row query prompts identifier verification, and call limits bound the loop. |

### Direct model call, structured decision, or agent?

The reporter already has the evidence it needs. It sends instructions and
evidence to the chat model and gets back an AI message containing prose.
The planner has a different job. Its output drives the next graph step, so
the application asks for named fields with a small set of possible values.
For example, the same pricing question with “create a follow-up issue”
can yield `source="both"` and `action="draft_issue"`. The source selects the
analyst. The action enables drafting and review.

The analyst needs several calls because the next question depends on what
the previous tool returned. A chat message carries instructions or input, an
AI message can request a tool call, and a tool message carries the result
back into the conversation. `create_agent` manages that loop.

Here is an abbreviated exchange for the pricing question. Each tool response
gives the model information it can use to choose its next call.

```text
User         How would the proposed price change affect gross profit?
Model        Requests linear_find_issue({"query": "Headphones pricing"}).
Application  Runs the lookup and returns the price change and demand scenarios.
Model        Requests a DuckDB query using those assumptions.
Application  Runs the read-only query and returns the calculated profits.
Model        Gross profit is higher in the scenario where demand stays flat.
```

In the agent result, these are entries in `result["messages"]`. The app
extracts the requested tool names and arguments into `tool_calls` so you can
inspect what ran. It keeps returned tool content in `evidence` and the final
analyst message in `analysis`. The reporter gets a compact version of the
evidence so large tool responses use less of the model's context window.
When you're checking a number in the final answer, start with the DuckDB
result that produced it. [nodes.py](../src/ai_business_pilot/graph/nodes.py)

The project defines its model settings in `create_chat_model()`. `ChatOllama`
is the LangChain integration that sends requests to Ollama, which runs the
local model. `await ...ainvoke(...)` waits for a model, tool, or graph call to
finish. The object before `.ainvoke()` tells you what is being run.
[model.py](../src/ai_business_pilot/model.py)

### Why wrap and limit the tools?

The Model Context Protocol (MCP) connects the application to capabilities exposed by another process or
service. LangChain presents those capabilities to the model as named tools
with argument schemas. The app filters that list by route, so the Linear
analyst sees the issue lookup and the combined analyst also sees DuckDB tools.
The lookup wrapper enforces search before retrieval. The model supplies
“Headphones pricing,” and the wrapper retrieves an ID from the search result.

Middleware runs around calls inside the analyst loop. If a SQL query returns
zero rows, the analyst gets a signal to check the product identifier and
try a revised query. SQL validation happens at the execution boundary, where
the app checks what the database is allowed to run.

The Linear lookup and its search-before-retrieval sequence live in
[mcp_tools.py](../src/ai_business_pilot/mcp_tools.py).

## LangGraph controls the workflow

**State, nodes, and edges.** `StateGraph(BusinessState, context_schema=BusinessContext)`
defines the workflow. State carries the question, route, evidence, and answer.
A node returns an update, such as `{"route": "both", "action": "none"}`.
An edge connects stages, and a conditional edge uses a Python routing function
to choose the next stage. `compile()` produces the runnable graph and attaches
the configured persistence services. See [builder.py](../src/ai_business_pilot/graph/builder.py)
and [state.py](../src/ai_business_pilot/graph/state.py).

Here is the planner transition in miniature. A fixed edge always runs the
planner after memory. The conditional edge reads the planner's state update
and chooses the corresponding investigator.

```python
workflow.add_edge("memory", "planner")
workflow.add_conditional_edges(
    "planner",
    route_question,
    {"duckdb": "duckdb", "linear": "linear", "both": "both"},
)
```

In the pricing example, the selected `both` node adds findings and tool
evidence to state. With `action="none"`, the next node is the reporter. With
`action="draft_issue"`, the next node tries to prepare a draft. If drafting
declines to propose one, the graph goes straight to the reporter.

**Checkpoint and store.** A checkpoint is a saved snapshot of the workflow's
state and progress for one conversation. Reuse its
`thread_id` for “Which scenario was best?” and the graph can use recent
history to resolve the reference while fetching fresh facts. The separate store
uses `user_id` to share explicit preferences across conversations. In the UI
these are backed by `AsyncSqliteSaver` and `AsyncSqliteStore`.

| Where a value lives | Example | What it serves |
|---|---|---|
| Graph state | Route, SQL evidence, draft | Passes work between nodes and can be saved by the checkpointer. |
| Run configuration | `thread_id` | Selects which conversation checkpoint to load or resume. |
| Runtime context | `BusinessContext(user_id=...)` | Gives nodes the identity to use for memory lookup. |
| Long-term store | A preference for concise reports | Lets a new thread retrieve explicit preferences for the same user. |

### What Streamlit loads on each operation

- **Open a conversation.** The UI reads the latest checkpoint by
  `thread_id` and displays the saved state. Viewing it needs only SQLite.
- **Send a question.** The runtime opens the checkpointer, memory store, and
  read-only MCP connections. It compiles the graph with those resources,
  invokes it with the question, and reads back the latest state for the UI.
- **Decide on a draft.** The runtime opens resources for a new operation and
  resumes the saved interrupt on the same thread. An approval also opens the
  Linear write adapter for the action nodes.

The graph object can be rebuilt for each operation because the checkpointer
persists the conversation state and where execution paused. The memory
store answers a different question: what preferences should carry across
conversations for this user? [ui/runtime.py](../src/ai_business_pilot/ui/runtime.py)

**Interrupt and resume.** The approval node calls `interrupt(payload)` with
the validated draft. The UI displays it and uses `Command` to supply the
decision on the same thread. Execution re-enters the interrupted node, so
external writes belong after approval. The write and verification stages use
bounded retries. An exact-title check helps recover when Linear created an
issue but the local run did not receive confirmation.

For example, the first run can stop after displaying a proposed monitoring
issue, and the next UI operation can resume it after a browser refresh.
Rejection records the decision in the thread. Approval gives the execution
node access to the write tools and the exact reviewed draft. LangGraph
provides the pause, resume, and retry mechanics. Application code checks
approval, checks for a duplicate, and verifies the Linear result.

Here is a simplified version of the two graph calls, using an already
compiled graph with the appropriate runtime resources. The second call is
for a pending approval only and rejects the draft.

```python
config = {"configurable": {"thread_id": thread_id}}
context = BusinessContext(user_id=user_id)

await graph.ainvoke({"question": question}, config=config, context=context)
await graph.ainvoke(
    Command(resume={"approved": False}), config=config, context=context
)
```

See [ui/runtime.py](../src/ai_business_pilot/ui/runtime.py) for how the UI opens
and closes SQLite and MCP resources around these calls and
[approval.py](../src/ai_business_pilot/approval.py) for the interrupt and write
checks. For a live walkthrough, follow the pricing and rejection examples in
[Manual acceptance](ACCEPTANCE.md).
