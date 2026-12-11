"""Clipboard in and out, with a plain-terminal fallback.

pyperclip is an optional extra (`pip install learnharness[proto]`). Without it,
or without a working clipboard, text is printed between BEGIN/END lines and
input is read from stdin. pyperclip is imported on use so tests can break it.
"""

from __future__ import annotations

import sys
from pathlib import Path

from learnharness.proto.errors import ProtoError


def _pyperclip():
    try:
        import pyperclip

        return pyperclip
    except ImportError:
        return None


def deliver(text: str, what: str) -> bool:
    """Copy `text` and confirm in one line; else print it. True if copied."""
    pc = _pyperclip()
    if pc is not None:
        try:
            pc.copy(text)
            print(f"Copied {what} to the clipboard ({len(text)} characters).")
            return True
        except Exception:  # no clipboard mechanism (headless, missing xclip)
            pass
    print(f"----- BEGIN {what} -----")
    print(text)
    print(f"----- END {what} -----")
    return False


def read_input(file: str | None, what: str) -> str:
    """Text from `file`, else the clipboard, else stdin (end with Ctrl-D)."""
    if file:
        try:
            text = Path(file).read_text(encoding="utf-8")
        except OSError as exc:
            raise ProtoError(f"cannot read {file}: {exc}") from None
    else:
        text = _from_clipboard(what)
        if text is None:
            print(f"Paste the {what}, then press Ctrl-D:", file=sys.stderr)
            text = sys.stdin.read()
    if not text.strip():
        raise ProtoError(f"the {what} is empty")
    return text


def _from_clipboard(what: str) -> str | None:
    pc = _pyperclip()
    if pc is None:
        return None
    try:
        text = pc.paste()
    except Exception:
        return None
    if not text or not text.strip():
        return None
    print(f"Read the {what} from the clipboard ({len(text)} characters).", file=sys.stderr)
    return text
