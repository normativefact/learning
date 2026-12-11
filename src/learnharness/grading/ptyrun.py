"""Run a command with a pseudo-terminal as stdout (and stdin when unused).

Some CLIs (agy -p at the time of writing) print nothing when stdout is a pipe.
A runner opts in with `pty = true` under [runners.<name>] in learn.toml.
cf. runners.py (the caller).

Not covered: terminal escape sequences are stripped with a regex, so a CLI that
draws a full-screen UI will still produce noise; the window size is fixed.
"""

from __future__ import annotations

import os
import pty
import re
import select
import signal
import subprocess
import time

_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")


def run_in_pty(argv: list[str], stdin_text: str | None, cwd: str | None, timeout: float) -> tuple[int, str, str]:
    """Return (exit code, stdout text, stderr text). Raises subprocess.TimeoutExpired."""
    master, slave = pty.openpty()
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE if stdin_text is not None else slave,
            stdout=slave,
            stderr=subprocess.PIPE,
            cwd=cwd,
            text=True,
            start_new_session=True,
        )
    finally:
        os.close(slave)
    if stdin_text is not None:
        try:
            proc.stdin.write(stdin_text)
            proc.stdin.close()
        except BrokenPipeError:
            pass
    chunks: list[bytes] = []
    deadline = time.monotonic() + timeout
    try:
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise subprocess.TimeoutExpired(argv, timeout)
            ready, _, _ = select.select([master], [], [], min(left, 0.5))
            if ready:
                try:
                    data = os.read(master, 65536)
                except OSError:  # EIO: the child closed its end
                    break
                if not data:
                    break
                chunks.append(data)
            elif proc.poll() is not None:
                break
        err = proc.stderr.read()
        proc.wait()
    finally:
        os.close(master)
    text = _ANSI.sub("", b"".join(chunks).decode("utf-8", errors="replace")).replace("\r\n", "\n").replace("\r", "")
    return proc.returncode, text, err
