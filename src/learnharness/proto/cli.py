"""`learn proto <command>`: argument parsing and error display for the prototype kit.

  init DIR      create the prototype folder        writer TOPIC ACTIVITY   copy the writer prompt
  hint          count a hint                        grader                  copy the grader prompt
  log           grade into the note, sheet row      cards TOPIC             Anki import file
cf. __init__.py. Registered by learnharness/cli.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

from learnharness.proto.errors import ProtoError


def _guard(fn):
    def wrapped(a) -> int:
        try:
            return fn(a) or 0
        except ProtoError as exc:
            print(f"learn proto: {exc}", file=sys.stderr)
            return 1
    return wrapped


def _ws(a):
    from learnharness.proto.workspace import find

    return find(a.dir)


def _init(a) -> int:
    from learnharness.proto.init import init_workspace

    print("\n".join(init_workspace(Path(a.directory), a.course, Path(a.vault) if a.vault else None)))
    return 0


def _writer(a) -> int:
    from learnharness.proto.activities import parse_kind
    from learnharness.proto.writer import start

    ws = _ws(a)
    start(ws, a.topic, parse_kind(a.activity), a.fade, a.prior_item, a.prior_attempt, a.force)
    return 0


def _hint(a) -> int:
    from learnharness.proto import state

    ws = _ws(a)
    cur = state.load(ws)
    cur["hints"] = cur.get("hints", 0) + 1
    state.save(ws, cur)
    print(f"Hints: {cur['hints']} (type HINT in the writer chat yourself)")
    return 0


def _grader(a) -> int:
    from learnharness.proto.grader import prepare

    prepare(_ws(a), a.key_file)
    return 0


def _log(a) -> int:
    from learnharness.proto.log import run

    run(_ws(a), a.grade_file, a.tangent_min, a.fair, a.friction, a.row)
    return 0


def _cards(a) -> int:
    from learnharness.proto.cards import write_cards

    path, n = write_cards(_ws(a), a.topic)
    print(f"Wrote {n} cards to {path}\nIn Anki: File → Import, then choose that file.")
    return 0


def register(sub) -> None:
    p = sub.add_parser("proto", help="manual-prototype kit: prompts, note, sheet row (no model calls)")
    cmds = p.add_subparsers(dest="proto_cmd", required=True)

    def add(name, fn, help_, dir_=True):
        s = cmds.add_parser(name, help=help_)
        s.set_defaults(fn=_guard(fn))
        if dir_:
            s.add_argument("--dir", help="prototype folder (default: search upwards for proto.toml)")
        return s

    s = add("init", _init, "create the prototype folder", dir_=False)
    s.add_argument("directory")
    s.add_argument("--course", default="intro-probability")
    s.add_argument("--vault", help="vault where `learn discover` left a course and source bank")
    s = add("writer", _writer, "copy the writer prompt and start an activity")
    s.add_argument("topic")
    s.add_argument("activity")
    s.add_argument("--fade", type=int, default=0)
    s.add_argument("--prior-item", metavar="FILE")
    s.add_argument("--prior-attempt", metavar="FILE")
    s.add_argument("--force", action="store_true", help="start even if an activity is still open")
    add("hint", _hint, "count a hint (you still type HINT in the writer chat)")
    s = add("grader", _grader, "copy the grader prompt")
    s.add_argument("--key-file", metavar="FILE")
    s = add("log", _log, "write the grade into the note and print the sheet row")
    s.add_argument("--grade-file", metavar="FILE")
    s.add_argument("--tangent-min", metavar="N")
    s.add_argument("--fair", metavar="yes|no|unsure")
    s.add_argument("--friction", metavar="TEXT")
    s.add_argument("--row", type=int, help="sheet row to paste at (default: 2 + activities logged so far)")
    s = add("cards", _cards, "write an Anki import file of a topic's question types")
    s.add_argument("topic")
