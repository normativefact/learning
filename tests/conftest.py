"""Shared fixtures: a temporary vault with a mock grader and a fixed clock."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from learnharness.engine.factory import build_service
from learnharness.grading.runners import MockRunner
from learnharness.vaultinit.init import init_vault


class FakeClock:
    def __init__(self):
        self.t = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        self.t += timedelta(minutes=1)
        return self.t


def set_generation(vault, mode: str, writer: str = "mock") -> None:
    """Rewrite the [generation] table in a vault's learn.toml."""
    path = vault / "learn.toml"
    head = path.read_text().split("[generation]")[0].rstrip()
    path.write_text(f'{head}\n\n[generation]\nmode = "{mode}"\nwriter = "{writer}"\nchecker_writer = "{writer}"\n')


@pytest.fixture
def vault(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    v = tmp_path / "vault"
    init_vault(v, "intro-probability", ["mock"])
    set_generation(v, "session")  # the v0 tests drive item writing themselves
    return v


@pytest.fixture
def svc(vault):
    service = build_service(vault, runners=[MockRunner()])
    service.clock = FakeClock()
    return service


def write_answer(svc, text: str) -> None:
    """Simulate the learner typing into the current item's answer area."""
    from learnharness.notes.markers import answer_end, answer_start

    s = svc.load_session()
    item = svc.repo.load_item(s.item_id)
    path = svc.config.vault / item.note_path
    note = path.read_text()
    start, end = answer_start(item.id), answer_end(item.id)
    before, rest = note.split(start, 1)
    _, after = rest.split(end, 1)
    path.write_text(f"{before}{start}\n{text}\n{end}{after}")


def register(svc, **overrides) -> dict:
    args = dict(
        content_md="Compute $P(A)$. End with Final answer.",
        reference_solution="The answer is 1/6 because there are six equally likely faces.",
        rubric="- 1/6 with reasoning",
        final_answer="1/6",
        check_type="symbolic",
        hints=["Count the outcomes.", "One face out of six."],
    )
    args.update(overrides)
    return svc.register_item(**args)
