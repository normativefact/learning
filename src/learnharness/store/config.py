"""The vault's settings file, learn.toml.

Example:
    course = "intro-probability"
    graders = ["codex", "claude"]      # tried in order; "mock" for offline runs
    diagnose_new_topics = true
    # state_dir = "/abs/path"          # default: outside the vault, cf. paths.py
    [runners.agy]
    command = ["agy-bridge", "{prompt}"]   # or: pty = true (run under a pseudo-terminal)
    [search_runners.agy]                   # command for calls that browse the web
    command = ["agy", "-p", "{prompt}"]

    [discovery]
    runner = "claude"                  # runs `learn discover` (web search)
    [generation]
    mode = "oneshot"                   # "oneshot": the engine writes items | "session": the agent does
    writer = "claude"                  # writes items; use a different family from the graders
    checker_writer = "claude-haiku"    # writes check scripts

cf. grading/runners.py for the default runner commands.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from learnharness.store.paths import default_state_dir

CONFIG_FILE = "learn.toml"


@dataclass
class Config:
    vault: Path
    state_dir: Path
    course: str = "intro-probability"
    graders: list[str] = field(default_factory=lambda: ["codex"])
    diagnose_new_topics: bool = True
    sessions_dir: str = "sessions"
    runner_commands: dict[str, list[str]] = field(default_factory=dict)
    search_commands: dict[str, list[str]] = field(default_factory=dict)
    runner_pty: frozenset[str] = frozenset()
    discovery_runner: str = "claude"
    generation_mode: str = "oneshot"
    writer: str = "claude"
    checker_writer: str = "claude-haiku"
    warnings: list[str] = field(default_factory=list)


def family(runner: str) -> str:
    """claude and claude-haiku are one model family; likewise any "<cli>-<model>"."""
    return runner.split("-")[0]


def load_config(vault: Path) -> Config:
    vault = vault.resolve()
    path = vault / CONFIG_FILE
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    state_dir = Path(data["state_dir"]).expanduser() if data.get("state_dir") else default_state_dir(vault)
    graders = data.get("graders", ["codex"])
    if isinstance(graders, str):
        graders = [graders]
    runners = {name: list(spec["command"]) for name, spec in data.get("runners", {}).items() if "command" in spec}
    search = {name: list(spec["command"]) for name, spec in data.get("search_runners", {}).items() if "command" in spec}
    pty = frozenset(name for name, spec in data.get("runners", {}).items() if spec.get("pty"))
    gen, disc = data.get("generation", {}), data.get("discovery", {})
    mode = gen.get("mode", "oneshot")
    if mode not in ("oneshot", "session"):
        raise ValueError(f"[generation] mode must be 'oneshot' or 'session', not {mode!r}")
    cfg = Config(
        vault=vault,
        state_dir=state_dir,
        course=data.get("course", "intro-probability"),
        graders=list(graders),
        diagnose_new_topics=bool(data.get("diagnose_new_topics", True)),
        sessions_dir=data.get("sessions_dir", "sessions"),
        runner_commands=runners,
        search_commands=search,
        runner_pty=pty,
        discovery_runner=disc.get("runner", "claude"),
        generation_mode=mode,
        writer=gen.get("writer", "claude"),
        checker_writer=gen.get("checker_writer", "claude-haiku"),
    )
    if mode == "oneshot" and cfg.writer != "mock" and cfg.graders and family(cfg.writer) == family(cfg.graders[0]):
        cfg.warnings.append(
            f"the writer ({cfg.writer}) and the first grader ({cfg.graders[0]}) are the same model family; "
            "a model grading its own questions is less reliable. Set [generation] writer to another family."
        )
    return cfg
