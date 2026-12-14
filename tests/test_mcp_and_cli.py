import asyncio
import json
import sys
import tomllib

from learnharness.cli import main
from learnharness.engine.factory import build_service
from learnharness.mcp_server.server import build_server
from learnharness.vaultinit.init import init_vault

TOOLS = {"tutor_status", "tutor_next", "tutor_register_item", "tutor_submit", "tutor_hint", "tutor_skip", "tutor_dispute"}


def test_server_registers_all_tools(vault):
    server = build_server(build_service(vault, runners=[]))
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == TOOLS


def _tutor_command(vault):
    return [sys.executable, "-m", "learnharness", "serve", "--vault", str(vault.resolve())]


def test_init_vault_writes_valid_configs(vault):
    assert json.loads((vault / ".mcp.json").read_text())["mcpServers"]["tutor"]["args"][-1] == str(vault.resolve())
    assert tomllib.loads((vault / ".codex/config.toml").read_text())["mcp_servers"]["tutor"]["command"]
    assert tomllib.loads((vault / "learn.toml").read_text())["graders"] == ["mock"]
    assert (vault / "CLAUDE.md").read_text().startswith("@AGENTS.md")
    data = json.loads((vault / "opencode.json").read_text())
    assert data["$schema"] == "https://opencode.ai/config.json"
    assert data["mcp"]["tutor"] == {"type": "local", "command": _tutor_command(vault), "enabled": True}
    for name in ("learn", "grade"):
        opencode = (vault / f".opencode/command/{name}.md").read_text()
        assert opencode == (vault / f".claude/commands/{name}.md").read_text()
        assert opencode.startswith("---\ndescription: ")


def test_init_vault_merges_existing_opencode_config(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    existing = {
        "$schema": "https://example.test/schema.json",
        "theme": "dark",
        "mcp": {"other": {"type": "local", "command": ["other"]}},
    }
    (vault / "opencode.json").write_text(json.dumps(existing), encoding="utf-8")
    report = init_vault(vault, "intro-probability", ["mock"])
    data = json.loads((vault / "opencode.json").read_text())
    assert data["$schema"] == "https://example.test/schema.json"
    assert data["theme"] == "dark"
    assert data["mcp"]["other"] == {"type": "local", "command": ["other"]}
    assert data["mcp"]["tutor"] == {"type": "local", "command": _tutor_command(vault), "enabled": True}
    assert ("opencode.json", "merged") in report


def test_init_vault_leaves_invalid_opencode_config(tmp_path, capsys):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "opencode.json").write_text("{not json", encoding="utf-8")
    report = init_vault(vault, "intro-probability", ["mock"])
    assert (vault / "opencode.json").read_text() == "{not json"
    assert ("opencode.json", "kept") in report
    assert "opencode.json" in capsys.readouterr().err


def test_cli_try_grader_mock(capsys):
    assert main(["try-grader", "mock"]) == 0
    assert "expected format" in capsys.readouterr().out
