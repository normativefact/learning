"""Run a model-written check script in a restricted subprocess.

The script defines `check(answer: str) -> bool`. It runs as `python -I` in a
fresh temporary directory, with a minimal environment (no proxy variables, no
inherited secrets), a wall-clock timeout, and CPU-time and file-size limits
(set by the launcher, so no preexec_fn in a threaded server).
On Linux, when `unshare` can create a network namespace without privileges, it
also has no network.

NOT covered: this is not a security boundary against hostile code. The script
can still read any file the user can read, spawn processes, use memory without
limit, and (where unshare is unavailable, e.g. macOS) reach the network. The
scripts come from a model that was told to write an answer checker, and every
script is tested against a reference answer and wrong answers before use; that
catches mistakes, not malice.
cf. checking/dispatch.py (caller), engine/checkscript.py (where scripts come from).
"""

from __future__ import annotations

import functools
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_S = 10.0  # wall clock; the CPU limit inside the launcher matches
_MARK = "@@CHECK-RESULT@@"
_LAUNCHER = f'''
import json, resource, sys
resource.setrlimit(resource.RLIMIT_CPU, ({int(TIMEOUT_S)}, {int(TIMEOUT_S)}))
resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
answer = json.loads(sys.stdin.read())["answer"]
ns = {{"__name__": "check_script"}}
exec(compile(open("check_script.py", encoding="utf-8").read(), "check_script.py", "exec"), ns)
print("{_MARK}" + json.dumps(bool(ns["check"](answer))))
'''


@dataclass(frozen=True)
class ScriptResult:
    ok: bool | None   # True / False from check(); None if the script failed to run
    error: str = ""


@functools.cache
def _unshare_prefix() -> tuple[str, ...]:
    exe = shutil.which("unshare")
    if exe and sys.platform.startswith("linux"):
        try:
            if subprocess.run([exe, "-rn", "true"], capture_output=True, timeout=5).returncode == 0:
                return (exe, "-rn", "--")
        except (OSError, subprocess.TimeoutExpired):
            pass
    return ()


def run_script(script: str, answer: str, timeout: float = TIMEOUT_S) -> ScriptResult:
    with tempfile.TemporaryDirectory(prefix="learn-check-") as tmp:
        (Path(tmp) / "check_script.py").write_text(script, encoding="utf-8")
        (Path(tmp) / "launcher.py").write_text(_LAUNCHER, encoding="utf-8")
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
        argv = [*_unshare_prefix(), sys.executable, "-I", "launcher.py"]
        proc = subprocess.Popen(
            argv, cwd=tmp, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True,
        )
        try:
            out, err = proc.communicate(json.dumps({"answer": answer}), timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return ScriptResult(None, f"timed out after {timeout:.0f}s")
    if proc.returncode != 0:
        return ScriptResult(None, (err.strip().splitlines() or [f"exit {proc.returncode}"])[-1][:300])
    for line in reversed(out.splitlines()):
        if line.startswith(_MARK):
            return ScriptResult(json.loads(line[len(_MARK):]))
    return ScriptResult(None, "check() produced no result")


def verify_script(script: str, reference: str, wrong_answers: list[str]) -> str | None:
    """Return None if the script accepts the reference and rejects every wrong answer, else the reason."""
    res = run_script(script, reference)
    if res.ok is None:
        return f"script failed on the reference answer: {res.error}"
    if not res.ok:
        return f"check({reference!r}) returned False; the reference answer must pass"
    for w in wrong_answers:
        res = run_script(script, w)
        if res.ok is None:
            return f"script failed on wrong answer {w!r}: {res.error}"
        if res.ok:
            return f"check({w!r}) returned True; this wrong answer must fail"
    return None
