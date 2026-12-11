"""Where the engine keeps its state.

State lives outside the vault (default ~/.local/share/learnharness/<vault>-<hash>)
so answer keys never appear in Obsidian or in the session agent's file search.
cf. repo.py for what is stored in each place.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path


def default_state_dir(vault: Path) -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    digest = hashlib.sha1(str(vault.resolve()).encode()).hexdigest()[:8]
    return base / "learnharness" / f"{vault.name}-{digest}"


@dataclass(frozen=True)
class StatePaths:
    root: Path

    @property
    def learner(self) -> Path:
        return self.root / "learner.json"

    @property
    def session(self) -> Path:
        return self.root / "session.json"

    @property
    def items(self) -> Path:
        return self.root / "items"

    @property
    def keys(self) -> Path:
        return self.root / "keys"

    @property
    def attempts(self) -> Path:
        return self.root / "attempts.jsonl"

    @property
    def disputes(self) -> Path:
        return self.root / "disputes.jsonl"

    @property
    def sources(self) -> Path:
        """Source bank per course (mark schemes, so outside the vault). cf. repo.py."""
        return self.root / "sources"

    @property
    def grader_workdir(self) -> Path:
        """Neutral cwd for grader subprocesses. cf. grading/runners.py."""
        return self.root / "grader-workdir"

    def ensure(self) -> None:
        for d in (self.root, self.items, self.keys, self.sources, self.grader_workdir):
            d.mkdir(parents=True, exist_ok=True)
