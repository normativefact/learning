"""Read and write session notes inside the vault.

Pure text manipulation is in notes/; this module only does the file I/O.
"""

from __future__ import annotations

from pathlib import Path

from learnharness.store.jsonio import write_text_atomic


def read_note(vault: Path, rel_path: str) -> str:
    path = vault / rel_path
    return path.read_text(encoding="utf-8") if path.exists() else ""


def write_note(vault: Path, rel_path: str, text: str) -> None:
    write_text_atomic(vault / rel_path, text)
