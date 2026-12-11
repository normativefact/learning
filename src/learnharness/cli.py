"""Command line: `learn <command>`.

  init-vault PATH   set up an Obsidian vault (cf. vaultinit/init.py)
  serve             run the MCP server over stdio (cf. mcp_server/server.py)
  status            print course progress for a vault
  courses           list available courses
  try-grader NAME   check that a grader CLI answers in the expected format
  smoke [NAME ...]  grading, empty-output and web-search checks per runner
The vault defaults to $LEARN_VAULT, then the current directory.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def _vault(arg: str | None) -> Path:
    return Path(arg or os.environ.get("LEARN_VAULT") or ".").resolve()


def _cmd_init(a) -> int:
    from learnharness.vaultinit.init import init_vault

    for rel, what in init_vault(Path(a.path), a.course, a.grader or ["codex"], a.force):
        print(f"{what:8} {rel}")
    print("\nNext: open the folder in Obsidian, then run `claude` (or codex) inside it and type /learn.")
    return 0


def _cmd_serve(a) -> int:
    from learnharness.mcp_server.server import serve

    serve(_vault(a.vault))
    return 0


def _cmd_status(a) -> int:
    from learnharness.engine.factory import build_service

    print(json.dumps(build_service(_vault(a.vault), runners=[]).status(), indent=2))
    return 0


def _cmd_courses(a) -> int:
    from learnharness.store.courses import list_courses

    print("\n".join(list_courses(_vault(a.vault))))
    return 0


def _cmd_try_grader(a) -> int:
    import tempfile

    from learnharness.grading.runners import make_runner
    from learnharness.grading.smoke import run_grader_check

    with tempfile.TemporaryDirectory() as tmp:
        ok, grade = run_grader_check(make_runner(a.name, cwd=tmp))
    print(json.dumps(grade.to_dict(), indent=2))
    print("\nOK: grader answered in the expected format." if ok else "\nProblem: see the feedback field above.")
    return 0 if ok else 1


def _cmd_smoke(a) -> int:
    import shutil
    import tempfile

    from learnharness.grading.runners import DEFAULT_COMMANDS, make_runner
    from learnharness.grading.smoke import format_table, smoke_runner, token_url
    from learnharness.store.config import load_config

    config = load_config(_vault(a.vault))
    commands = {**DEFAULT_COMMANDS, **config.runner_commands}
    names = a.names or [n for n, argv in commands.items() if shutil.which(argv[0])]
    token = a.token
    if token is None:
        token_file = Path(__file__).resolve().parents[2] / "docs" / "smoke-token.txt"
        if not token_file.exists():
            print("docs/smoke-token.txt not found (not a source checkout?); pass --token.", file=sys.stderr)
            return 2
        token = token_file.read_text().strip()
    url = token_url(a.branch)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:  # neutral cwd, never the repo or a vault
        for name in names:
            def make(pty, search, name=name):
                return make_runner(name, config.runner_commands, cwd=tmp, pty=pty,
                                   search=config.search_commands if search else None, timeout=a.timeout)
            print(f"smoke: {name} ...", file=sys.stderr, flush=True)
            rows.append(smoke_runner(name, make, token, url, pty=name in config.runner_pty))
    print(format_table(rows))
    return 0 if all(r.grading.ok and r.empty.ok and r.search.ok for r in rows) else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="learn", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init-vault", help="set up a vault")
    s.add_argument("path")
    s.add_argument("--course", default="intro-probability")
    s.add_argument("--grader", action="append", help="grader CLI, repeatable, tried in order (default: codex)")
    s.add_argument("--force", action="store_true", help="overwrite template files (never learn.toml)")
    s.set_defaults(fn=_cmd_init)
    for name, fn in (("serve", _cmd_serve), ("status", _cmd_status), ("courses", _cmd_courses)):
        s = sub.add_parser(name)
        s.add_argument("--vault")
        s.set_defaults(fn=fn)
    s = sub.add_parser("try-grader")
    s.add_argument("name", help="claude, codex, agy, gemini or mock")
    s.set_defaults(fn=_cmd_try_grader)
    s = sub.add_parser("smoke", help="check each runner: grading, empty output, web search")
    s.add_argument("names", nargs="*", help="claude, codex, agy, gemini, claude-haiku (default: all on PATH)")
    s.add_argument("--vault")
    s.add_argument("--branch", default="content-pipeline", help="branch holding docs/smoke-token.txt")
    s.add_argument("--token", help="expected token (default: read docs/smoke-token.txt)")
    s.add_argument("--timeout", type=float, default=240.0, help="seconds per call")
    s.set_defaults(fn=_cmd_smoke)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
