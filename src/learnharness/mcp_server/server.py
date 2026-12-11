"""MCP tools. Each tool is one call into TutorService; docstrings are what the
session agent reads, so they say when to call the tool.

cf. engine/service.py for behaviour; cli.py `learn serve` for startup.
"""

from __future__ import annotations

from pathlib import Path

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server
    from mcp.server.fastmcp.exceptions import ToolError

from learnharness.engine.errors import TutorError
from learnharness.engine.factory import build_service
from learnharness.engine.service import TutorService
from learnharness.mcp_server.instructions import INSTRUCTIONS


def _call(fn, *args):
    """Run a service method. Engine errors carry instructions for the agent, so
    they are re-raised as ToolError, whose message reaches the client intact
    (the SDK replaces other exceptions with a generic message)."""
    try:
        return fn(*args)
    except TutorError as exc:
        raise ToolError(str(exc)) from exc
    except Exception as exc:
        raise ToolError(f"Internal engine error ({type(exc).__name__}: {exc}). Tell the learner; do not retry blindly.") from exc


def build_server(service: TutorService) -> _Server:
    mcp = _Server(name="tutor", instructions=INSTRUCTIONS)

    @mcp.tool()
    def tutor_status() -> dict:
        """Course progress: each topic's stage, mode (beginner/expert) and mastery, and the session phase."""
        return _call(service.status)

    @mcp.tool()
    def tutor_next() -> dict:
        """Get the next activity. Normally the engine writes it and returns only the note path to tell the learner about
        (this can take up to a minute). If the result has a `brief` (fallback to session mode), follow it exactly to
        write the content, then call tutor_register_item."""
        return _call(service.next)

    @mcp.tool()
    def tutor_register_item(
        content_md: str,
        reference_solution: str,
        rubric: str = "",
        final_answer: str | None = None,
        check_type: str = "none",
        tolerance: float | None = None,
        hints: list[str] | None = None,
    ) -> dict:
        """Only for the session-mode fallback: hand the engine the content you wrote for the brief tutor_next returned. The engine stores the
        reference solution and rubric out of the learner's sight and writes content_md into the
        learner's note. content_md must not contain answers. check_type is 'none', 'symbolic' or
        'numeric'; final_answer uses sympy syntax (e.g. '1/6')."""
        return _call(service.register_item, content_md, reference_solution, rubric, final_answer, check_type, tolerance, hints)

    @mcp.tool()
    def tutor_submit() -> dict:
        """Grade the learner's answer from the note. Call when the learner says they are done."""
        return _call(service.submit)

    @mcp.tool()
    def tutor_hint() -> dict:
        """Give the next hint for the current item. Only after the learner has written an attempt."""
        return _call(service.hint)

    @mcp.tool()
    def tutor_skip(reason: str = "") -> dict:
        """Skip the current activity without grading, when the learner asks to."""
        return _call(service.skip, reason)

    @mcp.tool()
    def tutor_dispute(reason: str) -> dict:
        """Contest the last grade. Gets a second opinion from another grader and logs it for calibration."""
        return _call(service.dispute, reason)

    return mcp


def serve(vault: Path) -> None:
    build_server(build_service(vault)).run("stdio")
