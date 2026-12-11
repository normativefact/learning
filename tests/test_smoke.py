"""Smoke-check logic with fake runners. No real CLI is called."""

from learnharness.grading.runners import CommandRunner, EmptyOutputError, MockRunner, make_runner
from learnharness.grading.smoke import format_table, smoke_runner

TOKEN = "abcDEF0123456789"
URL = "https://example.invalid/token.txt"


class Fake:
    """Replies by prompt kind; `empty_unless_pty` mimics agy."""

    def __init__(self, name, pty, search, empty_unless_pty=False, search_reply=None):
        self.name, self.pty, self.search = name, pty, search
        self.empty_unless_pty, self.search_reply = empty_unless_pty, search_reply

    def run(self, prompt):
        if self.empty_unless_pty and not self.pty:
            raise EmptyOutputError(f"{self.name}: empty output")
        if "Fetch" in prompt:
            return self.search_reply if self.search_reply is not None else f"{TOKEN}\n"
        if "single word OK" in prompt:
            return "OK"
        return MockRunner().run(prompt).replace("Mock grade", "ok")  # grader JSON, low score on 'incorrect'


def make_factory(name, **kw):
    def make(pty, search):
        r = Fake(name, pty, search, **kw)
        return _Named(r, name)
    return make


class _Named:
    def __init__(self, inner, name):
        self.inner, self.name = inner, name

    def run(self, prompt):
        return self.inner.run(prompt)


def test_all_checks_pass():
    row = smoke_runner("claude", make_factory("claude"), TOKEN, URL)
    assert row.grading.ok and row.empty.ok and row.search.ok


def test_search_fails_when_token_missing():
    row = smoke_runner("claude", make_factory("claude", search_reply="FETCH FAILED"), TOKEN, URL)
    assert row.grading.ok and not row.search.ok and row.search.status == "fail"


def test_empty_output_fixed_by_pty_is_reported_with_agy_hint():
    row = smoke_runner("agy", make_factory("agy", empty_unless_pty=True), TOKEN, URL)
    assert row.empty.ok and row.empty.detail == "via pty"
    assert row.grading.ok and row.search.ok  # later checks use the pty runner
    text = format_table([row])
    assert "pty = true" in text
    assert any("pseudo-terminal" in n for n in row.notes)


def test_empty_output_not_fixed_skips_other_checks():
    def make(pty, search):
        class Always:
            name = "agy"

            def run(self, prompt):
                raise EmptyOutputError("agy: empty output")

        return Always()

    row = smoke_runner("agy", make, TOKEN, URL)
    assert row.empty.status == "empty output"
    assert row.grading.status == row.search.status == "skipped"
    assert "still empty output" in format_table([row])


def test_table_has_one_row_per_runner():
    rows = [smoke_runner(n, make_factory(n), TOKEN, URL) for n in ("claude", "codex")]
    lines = format_table(rows).splitlines()
    assert lines[0].startswith("| runner") and sum(1 for l in lines if l.startswith("| c")) == 2


def test_search_commands_and_haiku_defaults():
    r = make_runner("claude", search={})
    assert isinstance(r, CommandRunner) and r.argv.index("{prompt}") < r.argv.index("--allowedTools")
    assert make_runner("codex", search={}).argv[:3] == ["codex", "--search", "exec"]
    assert "sandbox_workspace_write.network_access=true" in make_runner("codex", search={}).argv
    assert make_runner("claude-haiku").argv == ["claude", "-p", "--model", "haiku", "{prompt}"]
    # agy has no search command yet: falls back to the grading one; learn.toml overrides
    assert make_runner("agy", search={}).argv == ["agy", "-p", "{prompt}"]
    assert make_runner("agy", search={"agy": ["agy", "-p", "--x", "{prompt}"]}).argv[2] == "--x"


def test_command_runner_empty_output_and_pty(tmp_path):
    empty = CommandRunner("t", ["true"])
    try:
        empty.run("x")
        raise AssertionError("expected EmptyOutputError")
    except EmptyOutputError:
        pass
    # a command that prints only when stdout is a tty
    script = "import sys; print('tty' if sys.stdout.isatty() else '')"
    argv = ["python3", "-c", script]
    assert CommandRunner("t", argv, pty=True).run("x").strip() == "tty"
    try:
        CommandRunner("t", argv).run("x")
        raise AssertionError("expected EmptyOutputError")
    except EmptyOutputError:
        pass


def test_timeout_kills_children_and_returns_promptly():
    import time

    from learnharness.grading.runners import RunnerError

    for pty in (False, True):
        r = CommandRunner("t", ["sh", "-c", "sleep 30 & wait"], timeout=1.0, pty=pty)
        start = time.monotonic()
        try:
            r.run("x")
            raise AssertionError("expected a timeout")
        except RunnerError as exc:
            assert "timed out" in str(exc)
        assert time.monotonic() - start < 5
