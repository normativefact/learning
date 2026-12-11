"""Run a model through a CLI's one-shot mode, on the user's subscription.

Each runner takes a prompt and returns the model's text. Commands are argv
lists; "{prompt}" is replaced by the prompt, and if no element contains it the
prompt goes to stdin. Override commands in the vault's learn.toml
(cf. store/config.py, [runners.<name>] command = [...]).

Runners may run under a pseudo-terminal (`pty = true`, cf. ptyrun.py).
Runners execute in a neutral working directory (cf. engine/factory.py) so the
grader does not load the vault's tutor instructions or MCP server.
"""

from __future__ import annotations

import os
import signal
import subprocess
from dataclasses import dataclass, field
from typing import Protocol

from learnharness.grading.ptyrun import run_in_pty

DEFAULT_COMMANDS: dict[str, list[str]] = {
    "claude": ["claude", "-p", "{prompt}"],
    "codex": ["codex", "exec", "--skip-git-repo-check", "{prompt}"],
    # agy -p has had a bug where stdout is empty under a non-TTY caller;
    # if so, point this at agy-headless-bridge's `agy-bridge` instead.
    "agy": ["agy", "-p", "{prompt}"],
    "gemini": ["gemini", "-p", "{prompt}"],
    "claude-haiku": ["claude", "-p", "--model", "haiku", "{prompt}"],
}

# Commands for calls that must browse the web. Search needs different flags from
# grading. A name missing here falls back to DEFAULT_COMMANDS. Override with
# [search_runners.<name>] command = [...] in learn.toml.
SEARCH_COMMANDS: dict[str, list[str]] = {
    # --allowedTools is variadic: it swallows a prompt that follows it, so the prompt comes first.
    "claude": ["claude", "-p", "{prompt}", "--allowedTools", "WebSearch,WebFetch"],
    "claude-haiku": ["claude", "-p", "{prompt}", "--model", "haiku", "--allowedTools", "WebSearch,WebFetch"],
    # --search is a top-level codex flag, not a `codex exec` flag.
    "codex": ["codex", "--search", "exec", "--skip-git-repo-check", "{prompt}"],
    # agy: no known headless search flags yet; same as grading until the smoke test says otherwise.
}


class RunnerError(RuntimeError):
    pass


class EmptyOutputError(RunnerError):
    """The command exited 0 but printed nothing."""


class Runner(Protocol):
    name: str

    def run(self, prompt: str) -> str: ...


def _run_group(argv: list[str], stdin: str | None, cwd: str | None, timeout: float) -> tuple[int, str, str]:
    """Run argv in its own process group, so a timeout kills the CLI's children too.

    stdin is closed (not inherited) when the prompt is an argument: codex exec appends
    piped stdin to the prompt and waits for EOF, so an inherited open pipe hangs it."""
    proc = subprocess.Popen(
        argv, stdin=subprocess.DEVNULL if stdin is None else subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd, start_new_session=True,
    )
    try:
        out, err = proc.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise
    return proc.returncode, out, err


@dataclass
class CommandRunner:
    name: str
    argv: list[str]
    cwd: str | None = None
    timeout: float = 300.0
    pty: bool = False  # run under a pseudo-terminal, cf. ptyrun.py

    def run(self, prompt: str) -> str:
        uses_arg = any("{prompt}" in a for a in self.argv)
        argv = [a.replace("{prompt}", prompt) for a in self.argv]
        stdin = None if uses_arg else prompt
        try:
            if self.pty:
                code, out, err = run_in_pty(argv, stdin, self.cwd, self.timeout)
            else:
                code, out, err = _run_group(argv, stdin, self.cwd, self.timeout)
        except FileNotFoundError as exc:
            raise RunnerError(f"{self.name}: command not found ({argv[0]})") from exc
        except subprocess.TimeoutExpired as exc:
            raise RunnerError(f"{self.name}: timed out after {self.timeout:.0f}s") from exc
        if code != 0:
            raise RunnerError(f"{self.name}: exit {code}: {err.strip()[-500:]}")
        if not out.strip():
            raise EmptyOutputError(f"{self.name}: empty output")
        return out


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


def make_runner(
    name: str,
    overrides: dict[str, list[str]] | None = None,
    cwd: str | None = None,
    search: dict[str, list[str]] | None = None,
    pty: bool = False,
    timeout: float = 300.0,
) -> Runner:
    """Build a runner. Pass `search` (the [search_runners] overrides, possibly empty)
    to get the web-search variant of the command."""
    if name == "mock":
        return MockRunner()
    commands = {**DEFAULT_COMMANDS, **(overrides or {})}
    if name not in commands:
        raise ValueError(f"unknown runner {name!r}; known: {', '.join(sorted(commands))}, mock")
    if search is not None:
        commands = {**commands, **SEARCH_COMMANDS, **search}
    return CommandRunner(name=name, argv=list(commands[name]), cwd=cwd, pty=pty, timeout=timeout)
