"""Build a TutorService for a vault.

cf. store/config.py (settings), store/courses.py (course), grading/runners.py (graders, writer).
"""

from __future__ import annotations

import logging
from pathlib import Path

from learnharness.engine.service import TutorService
from learnharness.grading.runners import Runner, make_runner
from learnharness.store.config import load_config
from learnharness.store.courses import load_course
from learnharness.store.kb import find_kb_map
from learnharness.store.paths import StatePaths
from learnharness.store.repo import StateRepo

log = logging.getLogger("learnharness")
WRITER_TIMEOUT_S = 420.0


def build_service(vault: Path, runners: list[Runner] | None = None, writer: Runner | None = None,
                  checker: Runner | None = None) -> TutorService:
    config = load_config(vault)
    course = load_course(config.course, config.vault)
    kb_map = find_kb_map(config.course, config.vault)
    paths = StatePaths(config.state_dir)
    repo = StateRepo(paths)
    def build(name: str, timeout: float = 300.0) -> Runner:
        return make_runner(name, config.runner_commands, cwd=str(paths.grader_workdir),
                           pty=name in config.runner_pty, timeout=timeout)

    for warning in config.warnings:
        log.warning(warning)
    if runners is None:
        runners = [build(name) for name in config.graders]
    oneshot = config.generation_mode == "oneshot"
    return TutorService(
        config=config, course=course, repo=repo, runners=runners,
        writer=writer if writer is not None else (build(config.writer, WRITER_TIMEOUT_S) if oneshot else None),
        checker=checker if checker is not None else (build(config.checker_writer, WRITER_TIMEOUT_S) if oneshot else None),
        kb_map=kb_map,
    )
