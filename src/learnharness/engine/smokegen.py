"""`learn smoke --generate`: write one item for the course's first topic and time it.

Runs in a throwaway vault and state directory, so the learner's progress, notes and
question bank are untouched (the real bank is only read). cf. cli.py, engine/oneshot.py.
"""

from __future__ import annotations

import dataclasses
import tempfile
import time
from pathlib import Path

from learnharness.engine.factory import build_service
from learnharness.store.config import Config, load_config
from learnharness.store.repo import StateRepo

SLOW_S = 60.0


def smoke_generate(vault: Path) -> tuple[bool, str]:
    real = load_config(vault)
    from learnharness.store.courses import load_course
    from learnharness.store.paths import StatePaths

    course = load_course(real.course, vault)
    bank = StateRepo(StatePaths(real.state_dir)).load_bank(course.id)
    with tempfile.TemporaryDirectory(prefix="learn-smoke-") as tmp:
        cfg: Config = dataclasses.replace(real, vault=Path(tmp) / "vault", state_dir=Path(tmp) / "state",
                                          generation_mode="oneshot")
        (cfg.vault / "courses").mkdir(parents=True)
        (cfg.vault / "courses" / f"{course.id}.yaml").write_text(_course_text(vault, course.id), encoding="utf-8")
        (cfg.vault / "learn.toml").write_text(_toml(cfg), encoding="utf-8")
        svc = build_service(cfg.vault)
        svc.repo.save_bank(course.id, bank)
        start = time.monotonic()
        out = svc.next()
        secs = time.monotonic() - start
        first = course.ordered()[0]
        if out.get("fallback"):
            return False, f"writer {cfg.writer}: FAILED after {secs:.1f}s on {first.id!r}: {out['next_step']}"
        item_id = svc.load_session().item_id
        key, item = svc.repo.load_key(item_id), svc.repo.load_item(item_id)
        lines = [
            f"writer {cfg.writer}, checker {cfg.checker_writer}: one {item.kind.value} item for {first.id!r} ({first.kind.value}) in {secs:.1f}s",
            f"  check: {key.check.type}; rubric tier {key.rubric_tier}; hints {len(item.hints)}; "
            f"tags: question_type={item.question_type or '-'} solo={item.solo_level} transfer={item.transfer}",
            *(f"  log: {x}" for x in key.generation_log),
        ]
        if secs > SLOW_S:
            lines.append(f"  over {SLOW_S:.0f}s: check Claude Code's MCP tool timeout (MCP_TOOL_TIMEOUT, in ms).")
        return True, "\n".join(lines)


def _course_text(vault: Path, course_id: str) -> str:
    local = vault / "courses" / f"{course_id}.yaml"
    if local.exists():
        return local.read_text(encoding="utf-8")
    from learnharness.store.courses import _packaged_dir

    return _packaged_dir().joinpath(f"{course_id}.yaml").read_text(encoding="utf-8")


def _toml(cfg: Config) -> str:
    import json

    cmds = "".join(f"[runners.{n}]\ncommand = {json.dumps(c)}\n" for n, c in cfg.runner_commands.items())
    pty = "".join(f"[runners.{n}]\npty = true\n" for n in cfg.runner_pty if n not in cfg.runner_commands)
    return (f'course = {json.dumps(cfg.course)}\ngraders = {json.dumps(cfg.graders)}\n'
            f'[generation]\nmode = "oneshot"\nwriter = {json.dumps(cfg.writer)}\nchecker_writer = {json.dumps(cfg.checker_writer)}\n'
            + cmds + pty)
