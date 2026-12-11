"""Command line: `learn <command>`.

  init-vault PATH   set up an Obsidian vault (cf. vaultinit/init.py)
  serve             run the MCP server over stdio (cf. mcp_server/server.py)
  status            print course progress for a vault
  courses           list available courses
  try-grader NAME   check that a grader CLI answers in the expected format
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

    from learnharness.grading.grader import grade_answer
    from learnharness.grading.runners import make_runner
    from learnharness.model.grades import MechanicalResult

    with tempfile.TemporaryDirectory() as tmp:
        runner = make_runner(a.name, cwd=tmp)
        grade = grade_answer([runner], "practice", "What is 2 + 3? End with 'Final answer: ...'.",
                             "2 + 3 = 5", "- Full credit for 5.", "2 + 3 = 6\nFinal answer: 6",
                             MechanicalResult(checked=True, correct=False, detail="6 vs expected 5"))
    print(json.dumps(grade.to_dict(), indent=2))
    ok = grade.grader == a.name and grade.score < 0.5
    print("\nOK: grader answered in the expected format." if ok else "\nProblem: see the feedback field above.")
    return 0 if ok else 1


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
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
