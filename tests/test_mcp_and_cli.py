import asyncio
import json
import tomllib

from learnharness.cli import main
from learnharness.engine.factory import build_service
from learnharness.mcp_server.server import build_server

TOOLS = {"tutor_status", "tutor_next", "tutor_register_item", "tutor_submit", "tutor_hint", "tutor_skip", "tutor_dispute"}


def test_server_registers_all_tools(vault):
    server = build_server(build_service(vault, runners=[]))
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == TOOLS


def test_init_vault_writes_valid_configs(vault):
    assert json.loads((vault / ".mcp.json").read_text())["mcpServers"]["tutor"]["args"][-1] == str(vault.resolve())
    assert tomllib.loads((vault / ".codex/config.toml").read_text())["mcp_servers"]["tutor"]["command"]
    assert tomllib.loads((vault / "learn.toml").read_text())["graders"] == ["mock"]
    assert (vault / "CLAUDE.md").read_text().startswith("@AGENTS.md")


def test_cli_try_grader_mock(capsys):
    assert main(["try-grader", "mock"]) == 0
    assert "expected format" in capsys.readouterr().out
