"""proto: init, writer prompts, note read-back, grader, log, cards, clipboard fallback. Offline."""

import json
import sys
from datetime import datetime, timedelta, timezone

import pytest

from learnharness.cli import main
from learnharness.model.activities import UNGRADED_KINDS, ActivityKind
from learnharness.model.sources import BankEntry, Source
from learnharness.proto import clip, clock, session_note, state
from learnharness.proto.activities import parse_kind
from learnharness.proto.errors import ProtoError
from learnharness.proto.init import init_workspace
from learnharness.proto.workspace import find
from learnharness.proto.writer import build_prompt, start
from learnharness.store.config import load_config
from learnharness.store.paths import StatePaths
from learnharness.store.repo import StateRepo

KEY = "Reference solution: 3! = 6.\nRubric:\n- 3 choices, then 2, then 1\nFinal answer: 6\nRubric tier: 1 https://x.org\nQuestion type: arrange\nSOLO level: 2\nTransfer: none\n"
GRADE = "Score: 0.8\nVerdict: partial\nFirst error: none\nMisconceptions: none\nFeedback: Good, but justify the 3!."


COURSE = """id: intro-probability
title: Intro
topics:
  - id: outcomes-events
    title: Outcomes and events
    kind: concept
  - id: counting
    title: Counting
    kind: procedure
    prereqs: [outcomes-events]
    summary: Multiplication principle.
    question_types:
      - id: arrange
        description: Count orderings of distinct objects.
      - id: choose
        description: Count subsets.
"""


@pytest.fixture
def times(monkeypatch):
    t = [datetime(2026, 12, 11, 9, 0, 0, tzinfo=timezone.utc)]

    def fake():
        t[0] += timedelta(minutes=7)
        return t[0]
    monkeypatch.setattr(clock, "now", fake)


@pytest.fixture
def ws(tmp_path, monkeypatch, times):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    vault = tmp_path / "vault"
    (vault / "courses").mkdir(parents=True)
    (vault / "courses" / "intro-probability.yaml").write_text(COURSE)
    StateRepo(StatePaths(load_config(vault).state_dir)).save_bank("intro-probability", [
        BankEntry("b1", "counting", "How many ways to seat 3?", "6", 1, [Source("https://x.org/ms", "Mark scheme")])])
    init_workspace(tmp_path / "vault" / "manual-prototype", vault=vault)
    return find(str(tmp_path / "vault" / "manual-prototype"))


def test_init_files_and_syllabus(ws):
    assert {p.name for p in ws.root.iterdir()} == {"proto.toml", "sessions", ".proto", "syllabus.md"}
    text = (ws.root / "syllabus.md").read_text()
    assert "| counting | Counting | procedure |" in text and "How many ways to seat 3?" in text
    assert "Tier 1 · [Mark scheme](https://x.org/ms)" in text and "| 6" not in text.split("# Question bank")[1]


def test_find_walks_up(ws):
    assert find(None, ws.sessions).root == ws.root
    with pytest.raises(ProtoError):
        find(None, ws.root.parent.parent)


@pytest.mark.parametrize("kind", [k for k in ActivityKind if k is not ActivityKind.CONSOLIDATION])
def test_writer_prompt_each_kind(ws, kind):
    p = build_prompt(ws, "counting", kind, 1)
    assert "TURN 1 (now)" in p and "Counting" in p and "tutor_register_item" not in p
    assert "- `arrange`: Count orderings" in p and "How many ways to seat 3?" in p and "id: b1  (tier 1" in p
    assert "<question types>" not in p and "<bank entries>" not in p and "<brief>" not in p


def test_writer_prompt_without_bank_and_types(ws, tmp_path):
    init_workspace(tmp_path / "bare")
    bare = find(str(tmp_path / "bare"))
    p = build_prompt(bare, "counting", ActivityKind.PRACTICE, 0)
    assert "Question bank for this topic (use an entry as given if it fits the activity): none" in p
    assert "Question types for this topic: none listed: propose one" in p
    assert "<question types>" not in p and "<bank entries>" not in p and "<brief>" not in p


def test_consolidation_needs_both_files(ws, tmp_path):
    with pytest.raises(ProtoError):
        build_prompt(ws, "counting", ActivityKind.CONSOLIDATION, 0)
    item, attempt = tmp_path / "i.md", tmp_path / "a.md"
    item.write_text("TASK <brief> {x}")
    attempt.write_text("MY TRY")
    p = build_prompt(ws, "counting", ActivityKind.CONSOLIDATION, 0, str(item), str(attempt))
    assert "TASK <brief> {x}" in p and "MY TRY" in p


def test_kind_aliases():
    assert parse_kind("Productive-Failure") is ActivityKind.PRODUCTIVE_FAILURE
    assert parse_kind("worked example") is ActivityKind.WORKED_EXAMPLE
    with pytest.raises(ProtoError):
        parse_kind("review")


def fill_note(ws, aid, question="Q?", answer="A!"):
    path = ws.sessions / "2026-12-11.md"
    t = path.read_text()
    t = t.replace(f"<!-- question:{aid} -->\n\n\n", f"<!-- question:{aid} -->\n{question}\n")
    t = t.replace(f"<!-- answer:{aid} -->\n\n\n", f"<!-- answer:{aid} -->\n{answer}\n")
    path.write_text(t)


def test_note_append_and_read_back(ws, capsys):
    aid = start(ws, "counting", ActivityKind.WORKED_EXAMPLE, 0)
    note = (ws.sessions / "2026-12-11.md").read_text()
    assert "· Counting · Worked example · fade 0" in note and f"<!-- item:{aid} kind:worked_example topic:counting -->" in note
    assert session_note.read_blocks(note, aid) == ("", "")
    fill_note(ws, aid)
    assert session_note.read_blocks((ws.sessions / "2026-12-11.md").read_text(), aid) == ("Q?", "A!")
    cur = state.load(ws)
    assert cur["id"] == aid and cur["hints"] == 0 and cur["note"] == "sessions/2026-12-11.md"
    with pytest.raises(ProtoError, match="still open"):
        start(ws, "counting", ActivityKind.PRACTICE, 0)


def test_grader_stops_on_empty_blocks_then_builds_prompt(ws, tmp_path, capsys):
    from learnharness.proto.grader import prepare

    aid = start(ws, "counting", ActivityKind.WORKED_EXAMPLE, 0)
    key = tmp_path / "key.txt"
    key.write_text(KEY)
    with pytest.raises(ProtoError, match="Question block"):
        prepare(ws, str(key))
    fill_note(ws, aid, answer="")
    with pytest.raises(ProtoError, match="Your answer"):
        prepare(ws, str(key))
    path = ws.sessions / "2026-12-11.md"
    path.write_text(path.read_text().replace(f"<!-- answer:{aid} -->\n\n", f"<!-- answer:{aid} -->\nA!\n"))
    capsys.readouterr()
    prepare(ws, str(key))
    out = capsys.readouterr().out
    assert "Activity type: Worked example" in out and "LEARNER'S ANSWER:\nA!" in out and "EXPECTED FINAL ANSWER: 6" in out
    assert (ws.work / f"{aid}.key.md").read_text() == KEY and state.load(ws)["answered_at"]


@pytest.mark.parametrize("kind", sorted(UNGRADED_KINDS, key=lambda k: k.value))
def test_grader_skips_ungraded(ws, capsys, kind):
    from learnharness.proto.grader import prepare

    start(ws, "counting", kind, 0)
    capsys.readouterr()
    prepare(ws, None)
    assert "grading skipped" in capsys.readouterr().out and state.load(ws)["answered_at"]


def test_full_run_log_and_cards(ws, tmp_path, capsys, monkeypatch):
    from learnharness.proto.grader import prepare
    from learnharness.proto.log import run

    aid = start(ws, "counting", ActivityKind.WORKED_EXAMPLE, 0)
    fill_note(ws, aid)
    state.save(ws, {**state.load(ws), "hints": 2})
    k, g = tmp_path / "k", tmp_path / "g"
    k.write_text(KEY)
    g.write_text(GRADE)
    prepare(ws, str(k))
    capsys.readouterr()
    run(ws, str(g), "3", "yes", "slow", ask=lambda p: "")
    out = capsys.readouterr().out
    assert "Paste at A2" in out and "Paste at H2" in out and out.index("A2") < out.index("H2")
    note = (ws.sessions / "2026-12-11.md").read_text()
    assert "> [!feedback] Score 0.8 · partial" in note and "> [!example]- Reference solution" in note
    done = json.loads((ws.done / f"{aid}.json").read_text())
    assert done["row"]["Hints"] == 2 and done["row"]["Grade fair?"] == "Yes" and done["grade"]["score"] == 0.8
    assert not state.exists(ws)
    assert "\t".join(["2026-12-11", "counting", "Worked example", "0", "0.8", "2"]) in out
    assert main(["proto", "cards", "counting", "--dir", str(ws.root)]) == 0
    lines = (ws.work / "anki-counting.txt").read_text().splitlines()
    assert lines[:4] == ["#separator:tab", "#html:false", "#deck:LH::Question types", "#notetype:Basic"]
    assert lines[4].startswith("Practice: Counting — ") and lines[4].count("\t") == 1


def test_log_stops_on_bad_score_without_changes(ws, tmp_path):
    from learnharness.proto.log import run

    aid = start(ws, "counting", ActivityKind.PRACTICE, 1)
    g = tmp_path / "g"
    g.write_text("Verdict: correct")
    with pytest.raises(ProtoError, match="Score"):
        run(ws, str(g), "", "", "", ask=lambda p: "")
    assert state.load(ws)["id"] == aid


def test_clipboard_fallback_prints_between_markers(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "pyperclip", None)  # import raises ImportError
    assert clip.deliver("hello", "the thing") is False
    out = capsys.readouterr().out
    assert "----- BEGIN the thing -----\nhello\n----- END the thing -----" in out
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO("from stdin"))
    assert clip.read_input(None, "reply") == "from stdin"


def test_clipboard_used_when_available(monkeypatch, capsys):
    box = {}
    fake = type(sys)("pyperclip")
    fake.copy, fake.paste = lambda t: box.update(t=t), lambda: box.get("t", "")
    monkeypatch.setitem(sys.modules, "pyperclip", fake)
    assert clip.deliver("abc", "x") is True and box["t"] == "abc"
    assert "BEGIN" not in capsys.readouterr().out and clip.read_input(None, "x") == "abc"
