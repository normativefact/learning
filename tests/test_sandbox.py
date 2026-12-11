"""Check scripts run in the sandbox: accepted, rejected, broken, timeout, isolated."""

from learnharness.checking.dispatch import run_check
from learnharness.checking.sandbox import run_script, verify_script
from learnharness.model.activities import CheckSpec

GOOD = "def check(answer):\n    return answer.strip().lower() in ('1/6', 'one sixth')\n"


def test_script_accepted():
    assert verify_script(GOOD, "1/6", ["1/3", "6"]) is None


def test_rejected_when_reference_fails():
    reason = verify_script("def check(a):\n    return False\n", "1/6", ["1/3"])
    assert reason and "reference answer must pass" in reason


def test_rejected_when_a_wrong_answer_passes():
    reason = verify_script("def check(a):\n    return True\n", "1/6", ["1/3"])
    assert reason and "'1/3'" in reason and "must fail" in reason


def test_timeout():
    res = run_script("def check(a):\n    while True:\n        pass\n", "x", timeout=1.5)
    assert res.ok is None and "timed out" in res.error


def test_crash_is_reported():
    res = run_script("def check(a):\n    raise ValueError('boom')\n", "x")
    assert res.ok is None and "boom" in res.error


def test_environment_is_minimal_and_cwd_is_temporary(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:1")
    monkeypatch.setenv("SECRET_TOKEN", "hunter2")
    script = ("import os\n"
              "def check(a):\n"
              "    return 'HTTP_PROXY' not in os.environ and 'SECRET_TOKEN' not in os.environ"
              " and 'learn-check-' in os.getcwd()\n")
    assert run_script(script, "x").ok is True


def test_dispatch_uses_script_and_broken_script_is_not_a_verdict():
    spec = CheckSpec("script", "1/6", script=GOOD)
    assert run_check(spec, "one sixth").correct is True
    assert run_check(spec, "1/2").correct is False
    assert run_check(spec, None).checked is False
    broken = run_check(CheckSpec("script", "1", script="def check(a):\n    1/0\n"), "1")
    assert broken.checked is False and "check script failed" in broken.detail


def test_no_network_when_unshare_is_available():
    import pytest

    from learnharness.checking.sandbox import _unshare_prefix

    if not _unshare_prefix():
        pytest.skip("unshare -rn not available; network is not blocked on this machine")
    script = ("import socket\n"
              "def check(a):\n"
              "    try:\n"
              "        socket.create_connection(('1.1.1.1', 80), timeout=2)\n"
              "    except OSError:\n"
              "        return True\n"
              "    return False\n")
    assert run_script(script, "x").ok is True
