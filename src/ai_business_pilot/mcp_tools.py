"""Compose safer application tools from low-level MCP tools."""

import json
from uuid import UUID, uuid4

from langchain_core.tools import BaseTool, tool


def find_mcp_tool(tools: list[BaseTool], logical_name: str) -> BaseTool:
    """Find an MCP tool whether or not its server prefix is present."""
    match = next(
        (
            candidate
            for candidate in tools
            if candidate.name == logical_name
            or candidate.name.endswith(f"_{logical_name}")
        ),
        None,
    )
    if match is None:
        raise ValueError(f"Required MCP tool unavailable: {logical_name}")
    return match


def _text_content(result: object) -> str:
    """Extract text from an MCP-backed LangChain tool result."""
    if isinstance(result, str):
        return result
    if isinstance(result, list):
        parts = [
            block["text"]
            for block in result
            if isinstance(block, dict) and isinstance(block.get("text"), str)
        ]
        if parts:
            return "\n".join(parts)
    raise ValueError("MCP tool returned no text content")


def _native_tool(tools: list[BaseTool], name: str) -> BaseTool | None:
    return next(
        (tool for tool in tools if tool.name == name or tool.name.endswith(f"_{name}")),
        None,
    )


async def _linear_payload(tool: BaseTool, arguments: dict) -> dict:
    message = await tool.ainvoke(
        {"type": "tool_call", "id": str(uuid4()), "name": tool.name, "args": arguments}
    )
    if message.status == "error":
        raise ValueError(f"Linear {tool.name} failed: {_text_content(message.content)}")
    payload = (message.artifact or {}).get("structured_content")
    if not isinstance(payload, dict):
        raise TypeError(f"Linear {tool.name} returned no structured result")
    return payload


def linear_issue_tools(tools: list[BaseTool], *, exact: bool = False) -> list[BaseTool]:
    """Adapt current Linear issue lookup to the app's existing tool contract."""
    retrieve = _native_tool(tools, "RetrieveEntities")
    search = _native_tool(tools, "ListIssues" if exact else "SearchEntities")
    if retrieve is None or search is None:
        return tools

    @tool("list_issues")
    async def list_issues(query: str) -> str:
        """Find Linear issues by title."""
        if exact:
            arguments = {
                "view": {"type": "All"},
                "filter": {"title": {"$contains": query}},
                "archiveMode": "all",
                "limit": 50,
            }
            issues = []
            while True:
                page = (await _linear_payload(search, arguments))["issues"]
                issues.extend(page)
                if len(page) < arguments["limit"]:
                    break
                arguments["skip"] = len(issues)
        else:
            payload = await _linear_payload(
                search, {"queries": [query[:200]], "entityType": "Issue"}
            )
            issues = payload["results"]
        return json.dumps({"issues": issues})

    @tool("get_issue")
    async def get_issue(id: str) -> str:
        """Retrieve a Linear issue by ID."""
        fields = ("id", "title", "identifier", "description", "status", "url")
        payload = await _linear_payload(
            retrieve,
            {
                "entities": [{"type": "Issue", "id": id}],
                "selectByType": {"Issue": dict.fromkeys(fields, True)},
            },
        )
        entities = payload["entities"]
        return json.dumps(entities[0] if entities else {})

    return [*tools, list_issues, get_issue]


def linear_creation_tools(tools: list[BaseTool]) -> list[BaseTool]:
    """Adapt the current create-only tool for the approval workflow."""
    tools = linear_issue_tools(tools, exact=True)
    create = _native_tool(tools, "CreateIssue")
    if create is None:
        return tools
    teams = _native_tool(list(reversed(tools)), "ListTeams")

    @tool("save_issue")
    async def save_issue(title: str, description: str, team: str, priority: int) -> str:
        """Create the issue from its approved fields."""
        try:
            team_reference = {"id": str(UUID(team))}
        except ValueError:
            if teams is None:
                raise ValueError("Linear ListTeams is required to resolve the approved team")
            matches = (await _linear_payload(teams, {"query": team}))["teams"]
            matches = [
                item
                for item in matches
                if team.casefold() in (item["name"].casefold(), item["key"].casefold())
            ]
            if len(matches) != 1:
                raise ValueError(f"Could not uniquely resolve the approved Linear team {team!r}")
            team_reference = {"id": matches[0]["id"]}
        result = await _linear_payload(
            create,
            {
                "title": title,
                "description": description,
                "team": team_reference,
                "priority": priority,
            },
        )
        return json.dumps(result)

    return [*tools, save_issue]


def create_linear_find_issue_tool(tools: list[BaseTool]) -> BaseTool:
    """Create a title-based lookup that resolves a real ID before retrieval."""
    tools = linear_issue_tools(tools)
    list_issues = find_mcp_tool(tools, "list_issues")
    get_issue = find_mcp_tool(tools, "get_issue")

    @tool("linear_find_issue")
    async def find_linear_issue(query: str) -> str:
        """Find and retrieve a Linear issue by approximate title or keywords."""
        search_result = await list_issues.ainvoke({"query": query})
        search_payload = json.loads(_text_content(search_result))
        issues = search_payload.get("issues", [])
        if not issues:
            return f"No Linear issue found for {query!r}."

        exact_match = next(
            (
                candidate
                for candidate in issues
                if candidate.get("title", "").strip().casefold()
                == query.strip().casefold()
            ),
            None,
        )
        if exact_match is not None:
            issue = exact_match
        elif len(issues) == 1:
            issue = issues[0]
        else:
            candidates = [
                {"id": candidate.get("id"), "title": candidate.get("title")}
                for candidate in issues[:5]
            ]
            return (
                f"Several Linear issues matched {query!r}. "
                "Retry with more specific title words. "
                f"Candidates: {json.dumps(candidates)}"
            )

        issue_result = await get_issue.ainvoke({"id": issue["id"]})
        return _text_content(issue_result)

    return find_linear_issue
