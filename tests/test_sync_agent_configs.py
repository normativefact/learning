"""Tests for scripts/sync_agent_configs.py and agent_specs/ drift checks."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "sync_agent_configs.py"
SPECS_DIR = ROOT / "agent_specs"
VAULT_DIR = ROOT / "LearningVault"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def _read_frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    _, fm_raw, _ = text.split("---\n", 2)
    return yaml.safe_load(fm_raw)


def test_sync_default_profiles_generates_claude_and_opencode_configs(tmp_path: Path) -> None:
    res = _run("--specs-dir", str(SPECS_DIR), "--vault-dir", str(tmp_path))
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["claude_profile"] == "claude-opus-balanced"
    assert out["opencode_profile"] == "inherit"
    assert out["total_files"] == 22

    # CLAUDE.md pointer
    assert (tmp_path / "CLAUDE.md").read_text(encoding="utf-8") == "@AGENTS.md\n"

    # Claude Code subagent frontmatter checks
    writer_fm = _read_frontmatter(tmp_path / ".claude" / "agents" / "study-writer.md")
    assert writer_fm["name"] == "study-writer"
    assert writer_fm["model"] == "opus"
    assert writer_fm["effort"] == "low"
    assert "Bash" in writer_fm["tools"] and "Edit" in writer_fm["tools"]
    assert "disallowedTools" not in writer_fm

    grader_fm = _read_frontmatter(tmp_path / ".claude" / "agents" / "study-grader.md")
    assert grader_fm["model"] == "opus"
    assert grader_fm["effort"] == "medium"
    assert "Bash" in grader_fm["tools"]
    assert "Edit" in grader_fm["disallowedTools"] and "Write" in grader_fm["disallowedTools"]

    planner_fm = _read_frontmatter(tmp_path / ".claude" / "agents" / "study-planner.md")
    assert planner_fm["model"] == "opus"
    assert planner_fm["effort"] == "medium"
    assert planner_fm["tools"] == "Read, Grep, Glob"
    assert "Bash" in planner_fm["disallowedTools"]

    flash_fm = _read_frontmatter(tmp_path / ".claude" / "agents" / "study-flashcards.md")
    assert flash_fm["model"] == "sonnet"
    assert flash_fm["effort"] == "low"

    # OpenCode default profile omits hardcoded model so it inherits active session model
    oc_writer_fm = _read_frontmatter(tmp_path / ".opencode" / "agents" / "study-writer.md")
    assert oc_writer_fm["mode"] == "subagent"
    assert "model" not in oc_writer_fm
    assert any(
        p["action"] == "shell" and "render_drill.py" in p["resource"] and p["effect"] == "allow"
        for p in oc_writer_fm["permissions"]
    )

    # Commands mirrored cleanly across both harnesses
    for cmd in ("learn.md", "grade.md", "drill.md", "tidy.md"):
        c_claude = (tmp_path / ".claude" / "commands" / cmd).read_text(encoding="utf-8")
        c_oc = (tmp_path / ".opencode" / "commands" / cmd).read_text(encoding="utf-8")
        assert c_claude == c_oc

    # Claude settings.json has deduplicated Bash allowlist + session effort cap
    settings = json.loads((tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert settings["effortLevel"] == "low"
    assert settings["maxEffortLevel"] == "medium"
    allow = settings["permissions"]["allow"]
    assert "Bash(uv run --project .. python ../scripts/study_db.py *)" in allow
    assert "Bash(uv run --project .. python ../scripts/render_drill.py *)" in allow
    assert len(allow) == len(set(allow))

    # --check passes immediately after sync
    chk = _run("--specs-dir", str(SPECS_DIR), "--vault-dir", str(tmp_path), "--check")
    assert chk.returncode == 0, chk.stdout + chk.stderr
    assert json.loads(chk.stdout)["in_sync"] is True

    # Modifying a generated file triggers drift failure
    (tmp_path / ".claude" / "agents" / "study-writer.md").write_text("drifted\n", encoding="utf-8")
    chk_fail = _run("--specs-dir", str(SPECS_DIR), "--vault-dir", str(tmp_path), "--check")
    assert chk_fail.returncode == 1
    drift = json.loads(chk_fail.stdout)
    assert drift["in_sync"] is False
    assert ".claude/agents/study-writer.md" in drift["changed"]


def test_profile_switching_for_deepseek_and_inherit(tmp_path: Path) -> None:
    res = _run(
        "--specs-dir",
        str(SPECS_DIR),
        "--vault-dir",
        str(tmp_path),
        "--claude-profile",
        "inherit",
        "--opencode-profile",
        "deepseek-fast",
    )
    assert res.returncode == 0, res.stderr

    writer_claude = _read_frontmatter(tmp_path / ".claude" / "agents" / "study-writer.md")
    assert writer_claude["model"] == "inherit"
    assert "effort" not in writer_claude
    inherit_settings = json.loads((tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert "effortLevel" not in inherit_settings
    assert "maxEffortLevel" not in inherit_settings

    writer_oc = _read_frontmatter(tmp_path / ".opencode" / "agents" / "study-writer.md")
    assert writer_oc["model"] == "opencode-go/deepseek-v4.1-flash#low"

    grader_oc = _read_frontmatter(tmp_path / ".opencode" / "agents" / "study-grader.md")
    assert grader_oc["model"] == "opencode-go/deepseek-v4.1-flash#medium"


def test_real_learning_vault_configs_are_in_sync() -> None:
    chk = _run("--specs-dir", str(SPECS_DIR), "--vault-dir", str(VAULT_DIR), "--check")
    assert chk.returncode == 0, (
        "LearningVault/.claude and .opencode drifted from agent_specs/. "
        "Run `uv run python scripts/sync_agent_configs.py`.\n"
        + chk.stdout
        + chk.stderr
    )
