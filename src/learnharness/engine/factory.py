"""Build a TutorService for a vault.

cf. store/config.py (settings), store/courses.py (course), grading/runners.py (graders).
"""

from __future__ import annotations

from pathlib import Path

from learnharness.engine.service import TutorService
from learnharness.grading.runners import Runner, make_runner
from learnharness.store.config import load_config
from learnharness.store.courses import load_course
from learnharness.store.paths import StatePaths
from learnharness.store.repo import StateRepo


def build_service(vault: Path, runners: list[Runner] | None = None) -> TutorService:
    config = load_config(vault)
    course = load_course(config.course, config.vault)
    paths = StatePaths(config.state_dir)
    repo = StateRepo(paths)
    if runners is None:
        runners = [
            make_runner(name, config.runner_commands, cwd=str(paths.grader_workdir), pty=name in config.runner_pty)
            for name in config.graders
        ]
    return TutorService(config=config, course=course, repo=repo, runners=runners)
