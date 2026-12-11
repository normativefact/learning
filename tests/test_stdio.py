"""The full loop over the real MCP stdio protocol, as a CLI agent would drive it."""

import asyncio
import json
import os
import sys

from learnharness.notes.markers import answer_end, answer_start


def _text(res) -> str:
    return res.content[0].text


def _is_error(res) -> bool:
    return getattr(res, "is_error", None) or getattr(res, "isError", False)


async def _drive(vault):
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    params = StdioServerParameters(
        command=sys.executable, args=["-m", "learnharness", "serve", "--vault", str(vault)], env={**os.environ}
    )
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            spec = json.loads(_text(await s.call_tool("tutor_next", {})))
            early = await s.call_tool("tutor_submit", {})
            reg = json.loads(_text(await s.call_tool("tutor_register_item", {
                "content_md": "What is the first step?", "reference_solution": "List the outcomes.",
                "rubric": "- names listing outcomes",
            })))
            note = vault / reg["note"]
            iid = reg["item_id"]
            note.write_text(note.read_text().replace(answer_start(iid) + "\n", answer_start(iid) + "\nList outcomes\n"))
            graded = json.loads(_text(await s.call_tool("tutor_submit", {})))
            return spec, early, graded, note.read_text(), answer_end(iid)


def test_full_loop_over_stdio(vault):
    spec, early, graded, note, end_marker = asyncio.run(_drive(vault))
    assert spec["kind"] == "diagnostic"
    assert _is_error(early) and "call tutor_register_item" in _text(early)  # guidance reaches the agent
    assert graded["status"] == "graded" and graded["graded_by"] == "mock"
    assert note.index("Score 0.70") > note.index(end_marker)
