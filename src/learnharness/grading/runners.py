"""Run a model through a CLI's one-shot mode, on the user's subscription.

Each runner takes a prompt and returns the model's text. Commands are argv
lists; "{prompt}" is replaced by the prompt, and if no element contains it the
prompt goes to stdin. Override commands in the vault's learn.toml
(cf. store/config.py, [runners.<name>] command = [...]).

Runners execute in a neutral working directory (cf. engine/factory.py) so the
grader does not load the vault's tutor instructions or MCP server.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from typing import Protocol

DEFAULT_COMMANDS: dict[str, list[str]] = {
    "claude": ["claude", "-p", "{prompt}"],
    "codex": ["codex", "exec", "--skip-git-repo-check", "{prompt}"],
    # agy -p has had a bug where stdout is empty under a non-TTY caller;
    # if so, point this at agy-headless-bridge's `agy-bridge` instead.
    "agy": ["agy", "-p", "{prompt}"],
    "gemini": ["gemini", "-p", "{prompt}"],
}


class RunnerError(RuntimeError):
    pass


class Runner(Protocol):
    name: str

    def run(self, prompt: str) -> str: ...


@dataclass
class CommandRunner:
    name: str
    argv: list[str]
    cwd: str | None = None
    timeout: float = 300.0

    def run(self, prompt: str) -> str:
        uses_arg = any("{prompt}" in a for a in self.argv)
        argv = [a.replace("{prompt}", prompt) for a in self.argv]
        try:
            proc = subprocess.run(
                argv,
                input=None if uses_arg else prompt,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=self.cwd,
            )
        except FileNotFoundError as exc:
            raise RunnerError(f"{self.name}: command not found ({argv[0]})") from exc
        except subprocess.TimeoutExpired as exc:
            raise RunnerError(f"{self.name}: timed out after {self.timeout:.0f}s") from exc
        if proc.returncode != 0:
            raise RunnerError(f"{self.name}: exit {proc.returncode}: {proc.stderr.strip()[-500:]}")
        if not proc.stdout.strip():
            raise RunnerError(f"{self.name}: empty output")
        return proc.stdout


@dataclass
class MockRunner:
    """Offline stand-in for tests and dry runs. Scores from the code check line."""

    name: str = "mock"
    calls: list[str] = field(default_factory=list)

    def run(self, prompt: str) -> str:
        self.calls.append(prompt)
        if "Code check result: correct" in prompt:
            score, verdict = 1.0, "correct"
        elif "Code check result: incorrect" in prompt:
            score, verdict = 0.3, "incorrect"
        else:
            score, verdict = 0.7, "partial"
        return (
            '{"score": %s, "verdict": "%s", "first_error": null, '
            '"misconceptions": [], "feedback": "Mock grade (no model was called)."}' % (score, verdict)
        )


def make_runner(name: str, overrides: dict[str, list[str]] | None = None, cwd: str | None = None) -> Runner:
    if name == "mock":
        return MockRunner()
    commands = {**DEFAULT_COMMANDS, **(overrides or {})}
    if name not in commands:
        raise ValueError(f"unknown grader {name!r}; known: {', '.join(sorted(commands))}, mock")
    return CommandRunner(name=name, argv=list(commands[name]), cwd=cwd)
