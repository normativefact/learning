"""The full loop over the real MCP stdio protocol, as a CLI agent would drive it."""

import asyncio
import json
import os
import re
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


async def _drive_oneshot(vault):
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    params = StdioServerParameters(
        command=sys.executable, args=["-m", "learnharness", "serve", "--vault", str(vault)], env={**os.environ}
    )
    seen = []  # every tool result text, to check that no answer key appears in any of them
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool("tutor_next", {})
            seen.append(_text(res))
            first = json.loads(_text(res))
            late_register = await s.call_tool("tutor_register_item", {"content_md": "x", "reference_solution": "y", "rubric": "z"})
            seen.append(_text(late_register))
            note = vault / first["note"]
            text = note.read_text()
            iid = re.search(r"<!-- item:(\w+) ", text).group(1)  # the learner sees the note, so the id is known
            note.write_text(text.replace(answer_start(iid) + "\n", answer_start(iid) + "\n1/6\nFinal answer: 1/6\n", 1))
            hint = await s.call_tool("tutor_hint", {})
            seen.append(_text(hint))
            graded = await s.call_tool("tutor_submit", {})
            seen.append(_text(graded))
            return first, late_register, json.loads(_text(graded)), seen, note.read_text()


def test_full_loop_over_stdio_in_oneshot_mode(vault):
    from conftest import set_generation

    set_generation(vault, "oneshot", "mock")
    first, late_register, graded, seen, note = asyncio.run(_drive_oneshot(vault))
    assert set(first) == {"note", "next_step"}  # nothing but a path and an instruction
    assert _is_error(late_register) and "Cannot register an item" in _text(late_register)
    assert graded["status"] == "graded" and graded["graded_by"] == "mock"
    assert "Score" in note
    everything = "\n".join(seen)
    assert "exactly one of them is a 3" not in everything  # the reference solution never crosses MCP before grading
    assert "- Counts 6 equally likely outcomes" not in everything  # nor the rubric
