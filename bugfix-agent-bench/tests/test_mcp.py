import json

import anyio
from mcp.client.client import Client

from bugbench.mcp_server import server


def _text(result) -> str:
    return "".join(c.text for c in result.content if c.type == "text")


def test_mcp_client_can_fix_and_submit(all_tasks):
    task = all_tasks["textkit-001"]

    async def scenario():
        async with Client(server) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            assert {"start_task", "edit_file", "run_tests", "submit"} <= names
            started = json.loads(_text(await client.call_tool("start_task", {"task_id": task.id})))
            ws = started["workspace_id"]
            bug = task.bug[0]
            edit = await client.call_tool("edit_file", {"workspace_id": ws, "path": bug.file,
                                                         "old_str": bug.replace, "new_str": bug.find})
            assert not edit.is_error
            bad = await client.call_tool("read_file", {"workspace_id": ws, "path": "../../etc/passwd"})
            assert bad.is_error and "outside the repository" in _text(bad)
            return json.loads(_text(await client.call_tool("submit", {"workspace_id": ws})))

    assert anyio.run(scenario)["resolved"] is True


def test_mcp_refuses_holdout():
    async def scenario():
        async with Client(server) as client:
            return await client.call_tool("start_task", {"task_id": "ledger-005"})

    assert anyio.run(scenario).is_error
