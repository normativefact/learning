"""`.proto/current.json`: the one activity in progress; finished ones move to `.proto/done/`.

Fields: id, topic, activity (ActivityKind value), fade, note (path relative to
the prototype folder), started_at, answered_at (None until graded), hints.
"""

from __future__ import annotations

from learnharness.proto.errors import ProtoError
from learnharness.proto.workspace import Workspace
from learnharness.store.jsonio import read_json, write_json


def _path(ws: Workspace):
    return ws.work / "current.json"


def exists(ws: Workspace) -> bool:
    return _path(ws).exists()


def load(ws: Workspace) -> dict:
    data = read_json(_path(ws))
    if not data:
        raise ProtoError("no activity in progress; start one with `learn proto writer`")
    return data


def save(ws: Workspace, data: dict) -> None:
    write_json(_path(ws), data)


def finish(ws: Workspace, extra: dict) -> None:
    """Move current.json to done/<id>.json, adding `extra` (the grade, the sheet row)."""
    data = load(ws)
    write_json(ws.done / f"{data['id']}.json", {**data, **extra})
    _path(ws).unlink()


def logged_count(ws: Workspace) -> int:
    return len(list(ws.done.glob("*.json"))) if ws.done.is_dir() else 0
