"""Write the tutoring files into a vault (an Obsidian folder).

Template text lives in resources/vault_template/; MCP configs come from configs.py.
Existing files are kept unless force=True; learn.toml is never overwritten.
opencode.json is merged to preserve other keys, or left alone with a warning if invalid.
"""

from __future__ import annotations

import json
import sys
from importlib.resources import files
from pathlib import Path

from learnharness.vaultinit import configs


def _template(name: str) -> str:
    return files("learnharness").joinpath("resources", "vault_template", name).read_text(encoding="utf-8")


def planned_files(vault: Path, course: str, graders: list[str]) -> dict[str, str]:
    return {
        "AGENTS.md": _template("AGENTS.md"),
        "CLAUDE.md": "@AGENTS.md\n",
        "README.md": _template("README.md"),
        ".claude/commands/learn.md": _template("commands/learn.md"),
        ".claude/commands/grade.md": _template("commands/grade.md"),
        ".opencode/command/learn.md": _template("commands/learn.md"),
        ".opencode/command/grade.md": _template("commands/grade.md"),
        ".mcp.json": configs.mcp_servers_json(vault),
        ".claude/settings.json": configs.claude_settings_json(),
        ".codex/config.toml": configs.codex_config_toml(vault),
        ".agents/mcp_config.json": configs.mcp_servers_json(vault),
        "opencode.json": configs.opencode_config_json(vault),
        "sessions/.gitkeep": "",
        "learn.toml": configs.learn_toml(course, graders),
    }


def _write_opencode(path: Path, vault: Path) -> str:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            data = None
        if not isinstance(data, dict):
            print(f"warning: {path} is not valid JSON; leaving it unchanged", file=sys.stderr)
            return "kept"
        path.write_text(configs.opencode_config_json(vault, data), encoding="utf-8")
        return "merged"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(configs.opencode_config_json(vault), encoding="utf-8")
    return "written"


def init_vault(vault: Path, course: str, graders: list[str], force: bool = False) -> list[tuple[str, str]]:
    """Return (path, "written" | "merged" | "kept") for each file."""
    vault = vault.resolve()
    vault.mkdir(parents=True, exist_ok=True)
    report = []
    for rel, text in planned_files(vault, course, graders).items():
        path = vault / rel
        if rel == "opencode.json":
            report.append((rel, _write_opencode(path, vault)))
            continue
        keep = path.exists() and (not force or rel == "learn.toml")
        if keep:
            report.append((rel, "kept"))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        report.append((rel, "written"))
    return report
