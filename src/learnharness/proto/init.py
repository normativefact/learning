"""`learn proto init`: create proto.toml, sessions/, .proto/ and syllabus.md.

Re-running is safe: proto.toml and syllabus.md are rewritten, nothing is deleted.
"""

from __future__ import annotations

from pathlib import Path

from learnharness.proto.syllabus import render_syllabus
from learnharness.proto.workspace import DEFAULT_COURSE, Workspace, write_config
from learnharness.store.config import load_config
from learnharness.store.jsonio import write_text_atomic
from learnharness.store.paths import StatePaths
from learnharness.store.repo import StateRepo


def init_workspace(directory: Path, course_id: str = DEFAULT_COURSE, vault: Path | None = None) -> list[str]:
    root = directory.resolve()
    vault = vault.expanduser().resolve() if vault else None
    root.mkdir(parents=True, exist_ok=True)
    ws = Workspace(root, course_id, vault)
    course = ws.course()
    notes = []
    bank = None
    if vault is not None:
        paths = StatePaths(load_config(vault).state_dir)
        if (paths.sources / f"{course_id}.jsonl").is_file():
            bank = StateRepo(paths).load_bank(course_id)
            notes.append(f"question bank: {len(bank)} entries")
        else:
            notes.append(f"no source bank for {course_id} under {paths.sources}")
    write_config(root, course_id, vault)
    ws.sessions.mkdir(exist_ok=True)
    ws.work.mkdir(exist_ok=True)
    write_text_atomic(root / "syllabus.md", render_syllabus(course, bank))
    return [f"created {root}: proto.toml, sessions/, .proto/, syllabus.md ({len(course.topics)} topics)", *notes]
