"""Contents of each CLI's MCP config, pointing at `learn serve --vault <abs path>`.

Paths are absolute because CLIs do not agree on the working directory they
start MCP servers in.
  Claude Code   .mcp.json + .claude/settings.json (enable the server, allow its tools)
  Codex         .codex/config.toml   (loaded only once the project is trusted)
  Antigravity   .agents/mcp_config.json  (format assumed to match mcpServers JSON; unverified)
  OpenCode      opencode.json        (merged into an existing file to keep other keys)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SERVER_NAME = "tutor"
OPENCODE_SCHEMA = "https://opencode.ai/config.json"


def server_command(vault: Path) -> tuple[str, list[str]]:
    return sys.executable, ["-m", "learnharness", "serve", "--vault", str(vault.resolve())]


def mcp_servers_json(vault: Path) -> str:
    cmd, args = server_command(vault)
    return json.dumps({"mcpServers": {SERVER_NAME: {"command": cmd, "args": args}}}, indent=2) + "\n"


def claude_settings_json() -> str:
    data = {"enabledMcpjsonServers": [SERVER_NAME], "permissions": {"allow": [f"mcp__{SERVER_NAME}"]}}
    return json.dumps(data, indent=2) + "\n"


def codex_config_toml(vault: Path) -> str:
    cmd, args = server_command(vault)
    return (
        f"[mcp_servers.{SERVER_NAME}]\n"
        f"command = {json.dumps(cmd)}\n"
        f"args = {json.dumps(args)}\n"
    )


def opencode_config_json(vault: Path, existing: dict | None = None) -> str:
    cmd, args = server_command(vault)
    server = {"type": "local", "command": [cmd, *args], "enabled": True}
    if existing is None:
        data = {"$schema": OPENCODE_SCHEMA, "mcp": {SERVER_NAME: server}}
    else:
        data = dict(existing)
        data.setdefault("$schema", OPENCODE_SCHEMA)
        mcp = data.get("mcp")
        data["mcp"] = {**(mcp if isinstance(mcp, dict) else {}), SERVER_NAME: server}
    return json.dumps(data, indent=2) + "\n"


def learn_toml(course: str, graders: list[str]) -> str:
    return (
        "# learnharness settings. cf. src/learnharness/store/config.py in the engine repo.\n"
        f"course = {json.dumps(course)}\n"
        "# Graders are tried in order. Pick a different model family from the CLI you tutor in.\n"
        f"graders = {json.dumps(graders)}\n"
        "diagnose_new_topics = true\n"
        "\n"
        "[generation]\n"
        '# "oneshot": the engine has a writer model produce each activity, so the session agent never sees answers.\n'
        '# "session": the session agent writes them (v0 behaviour).\n'
        'mode = "oneshot"\n'
        "# Use a different model family from the graders. claude and claude-haiku count as one family.\n"
        'writer = "claude"\n'
        'checker_writer = "claude-haiku"\n'
        "\n"
        "[discovery]\n"
        'runner = "claude"   # used by `learn discover`; needs web search\n'
        "\n"
        "# Override a grader command if your CLI needs other flags, for example:\n"
        "# [runners.agy]\n"
        '# command = ["agy-bridge", "{prompt}"]\n'
    )
