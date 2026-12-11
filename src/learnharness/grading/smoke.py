"""Smoke checks for runner CLIs: does each one grade, print, and search?

Three checks per runner, each timed:
  grading  a known wrong answer must come back as valid grader JSON, low score
  empty    exit 0 with empty stdout is reported; retried under a pseudo-terminal
  search   the runner fetches a URL and returns the token found there

Runners are built by a factory passed in, so tests use fakes and never call a
CLI. cf. runners.py (commands, pty), cli.py (`learn smoke`, `learn try-grader`).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from learnharness.grading.grader import grade_answer
from learnharness.grading.runners import EmptyOutputError, Runner, RunnerError
from learnharness.model.grades import Grade, MechanicalResult

# make(pty, search) -> Runner
RunnerFactory = Callable[[bool, bool], Runner]

SMOKE_REPO = "normativefact/learning"
SMOKE_FILE = "docs/smoke-token.txt"

AGY_EMPTY_HINT = (
    "agy prints nothing when stdout is a pipe. Workarounds: set `pty = true` under "
    "[runners.agy] in learn.toml (runs it under a pseudo-terminal), or point "
    "[runners.agy] command at a bridge such as agy-headless-bridge's `agy-bridge`."
)


@dataclass
class Check:
    status: str  # pass | fail | empty output | error | skipped
    seconds: float = 0.0
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "pass"


@dataclass
class SmokeRow:
    name: str
    grading: Check = field(default_factory=lambda: Check("skipped"))
    empty: Check = field(default_factory=lambda: Check("skipped"))
    search: Check = field(default_factory=lambda: Check("skipped"))
    notes: list[str] = field(default_factory=list)


def token_url(branch: str) -> str:
    return f"https://raw.githubusercontent.com/{SMOKE_REPO}/{branch}/{SMOKE_FILE}"


def run_grader_check(runner: Runner) -> tuple[bool, Grade]:
    """The try-grader check: a wrong answer must be graded low, by this runner."""
    grade = grade_answer(
        [runner], "practice", "What is 2 + 3? End with 'Final answer: ...'.",
        "2 + 3 = 5", "- Full credit for 5.", "2 + 3 = 6\nFinal answer: 6",
        MechanicalResult(checked=True, correct=False, detail="6 vs expected 5"),
    )
    return grade.grader == runner.name and grade.score < 0.5, grade


def _timed(fn: Callable[[], Check]) -> Check:
    start = time.monotonic()
    check = fn()
    check.seconds = time.monotonic() - start
    return check


def _grading(runner: Runner) -> Check:
    ok, grade = run_grader_check(runner)
    if ok:
        return Check("pass", detail=f"score {grade.score}")
    status = "empty output" if "empty output" in grade.feedback else "fail"
    return Check(status, detail=grade.feedback[:200])


def _ping(runner: Runner) -> Check:
    try:
        out = runner.run("Reply with the single word OK.")
    except EmptyOutputError as exc:
        return Check("empty output", detail=str(exc))
    except RunnerError as exc:
        return Check("error", detail=str(exc)[:200])
    return Check("pass", detail=out.strip()[:40])


def _search(runner: Runner, token: str, url: str) -> Check:
    prompt = (f"Fetch {url} and reply with the exact text of the file and nothing else. "
              "Use any tool you have: web search or fetch, or curl in a shell. "
              "Do not guess; if you cannot fetch it, say FETCH FAILED.")
    try:
        out = runner.run(prompt)
    except EmptyOutputError as exc:
        return Check("empty output", detail=str(exc))
    except RunnerError as exc:
        return Check("error", detail=str(exc)[:200])
    if token in out:
        return Check("pass")
    return Check("fail", detail=f"token not in reply: {out.strip()[:120]!r}")


def smoke_runner(name: str, make: RunnerFactory, token: str, url: str, pty: bool = False) -> SmokeRow:
    row = SmokeRow(name)
    use_pty = pty
    row.empty = _timed(lambda: _ping(make(use_pty, False)))
    if row.empty.status == "empty output":
        if name == "agy":
            row.notes.append(AGY_EMPTY_HINT)
        retry = _timed(lambda: _ping(make(True, False)))
        if retry.ok:
            use_pty = True
            row.notes.append(f"pty fixes empty output ({retry.seconds:.1f}s): set `pty = true` under [runners.{name}]")
            row.empty = Check("pass", row.empty.seconds + retry.seconds, "via pty")
        else:
            row.notes.append(f"still {retry.status} under a pseudo-terminal")
            row.empty = Check("empty output", row.empty.seconds + retry.seconds, retry.detail)
            row.grading = Check("skipped", detail="empty output")
            row.search = Check("skipped", detail="empty output")
            return row
    elif row.empty.status == "error":
        row.grading = Check("skipped", detail="runner failed")
        row.search = Check("skipped", detail="runner failed")
        return row
    row.grading = _timed(lambda: _grading(make(use_pty, False)))
    row.search = _timed(lambda: _search(make(use_pty, True), token, url))
    if not row.search.ok and name == "agy":
        row.notes.append("agy search uses the grading command; set [search_runners.agy] command in learn.toml")
    return row


def _cell(c: Check) -> str:
    return c.status if c.status == "skipped" else f"{c.status} {c.seconds:.1f}s"


def format_table(rows: list[SmokeRow]) -> str:
    head = ["runner", "grading", "empty output", "search"]
    body = [[r.name, _cell(r.grading), _cell(r.empty), _cell(r.search)] for r in rows]
    widths = [max(len(x[i]) for x in [head, *body]) for i in range(4)]
    line = lambda cells: "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"  # noqa: E731
    out = [line(head), "|" + "|".join("-" * (w + 2) for w in widths) + "|", *(line(b) for b in body)]
    for r in rows:
        for c in (r.grading, r.empty, r.search):
            if c.detail and not c.ok and c.status != "skipped":
                out.append(f"  {r.name}: {c.status}: {c.detail}")
        out.extend(f"  {r.name}: {n}" for n in r.notes)
    return "\n".join(out)
