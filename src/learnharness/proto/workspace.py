"""The prototype folder: proto.toml, sessions/, .proto/ (working state).

Every command finds proto.toml in the current directory or a parent, or takes --dir.
cf. state.py for .proto/current.json, init.py for creating the folder.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

from learnharness.model.topics import Course, Topic
from learnharness.proto.errors import ProtoError
from learnharness.store.courses import load_course
from learnharness.store.jsonio import write_text_atomic

CONFIG = "proto.toml"
DEFAULT_COURSE = "intro-probability"


@dataclass(frozen=True)
class Workspace:
    root: Path
    course_id: str = DEFAULT_COURSE
    vault: Path | None = None

    @property
    def sessions(self) -> Path:
        return self.root / "sessions"

    @property
    def work(self) -> Path:
        return self.root / ".proto"

    @property
    def done(self) -> Path:
        return self.work / "done"

    def course(self) -> Course:
        try:
            return load_course(self.course_id, self.vault)
        except FileNotFoundError as exc:
            raise ProtoError(str(exc)) from None

    def topic(self, topic_id: str) -> Topic:
        course = self.course()
        try:
            return course.topic(topic_id)
        except KeyError:
            raise ProtoError(f"unknown topic {topic_id!r}. Topics: {', '.join(course.topics)}") from None


def write_config(root: Path, course_id: str, vault: Path | None) -> None:
    import json

    lines = [f"course = {json.dumps(course_id)}"]
    if vault is not None:
        lines.append(f"vault = {json.dumps(str(vault))}")
    write_text_atomic(root / CONFIG, "\n".join(lines) + "\n")


def find(dir_arg: str | None = None, start: Path | None = None) -> Workspace:
    """Load the workspace from --dir, or search the current directory and its parents."""
    if dir_arg:
        root = Path(dir_arg).resolve()
        if not (root / CONFIG).is_file():
            raise ProtoError(f"no {CONFIG} in {root}; run `learn proto init` first")
    else:
        here = (start or Path.cwd()).resolve()
        root = next((d for d in (here, *here.parents) if (d / CONFIG).is_file()), None)
        if root is None:
            raise ProtoError(f"no {CONFIG} here or in a parent folder; run `learn proto init` or pass --dir")
    data = tomllib.loads((root / CONFIG).read_text(encoding="utf-8"))
    vault = Path(data["vault"]).expanduser() if data.get("vault") else None
    return Workspace(root, data.get("course", DEFAULT_COURSE), vault)
