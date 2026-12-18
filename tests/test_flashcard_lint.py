"""Unit and CLI tests for scripts/flashcard_lint.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
LINT_SCRIPT = SCRIPTS / "flashcard_lint.py"

sys.path.insert(0, str(SCRIPTS))
from flashcard_lint import lint_flashcard  # noqa: E402


def _run_lint(*args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(LINT_SCRIPT), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


def test_clean_atomic_latex_card_passes():
    front = r"In the pinhole extrinsic transform $X_C = R X_W + t$, what formula gives the camera centre $C_W$ in world coordinates?"
    back = (
        "$$C_W = -R^\\top t$$\n\n"
        "- Found by setting $X_C = 0$.\n"
        "- Trap: $t$ is the world origin in camera coordinates, not the camera position."
    )
    res = lint_flashcard(front, back)
    assert res["ok"] is True
    assert res["errors"] == []
    assert res["warnings"] == []


def test_deictic_references_rejected():
    res1 = lint_flashcard(
        "Camera/image axis convention used here: which way does $+Z_C$ point?",
        "**Forward along the optical axis.**",
    )
    assert not res1["ok"]
    assert any(e["code"] == "deictic_reference" for e in res1["errors"])

    res2 = lint_flashcard(
        "In this worked example, what is the focal length $f$?",
        "Distance from camera centre to the image plane.",
    )
    assert not res2["ok"]
    assert any(e["code"] == "deictic_reference" for e in res2["errors"])


def test_unwrapped_math_rejected_in_front_and_back():
    res_front = lint_flashcard(
        "Write the projective camera equation relating X_tilde_W to pixel x_tilde using K^{-1}.",
        r"$$\tilde{x} \sim K [R \mid t] \tilde{X}_W$$",
    )
    assert not res_front["ok"]
    codes = {(e["code"], e["field"]) for e in res_front["errors"]}
    assert ("unwrapped_math", "front") in codes

    res_back = lint_flashcard(
        r"For homogeneous vector $p = (p_1, p_2, p_3)^\top$ with $p_3 \neq 0$, how is $(u, v)$ computed?",
        "Compute (p_1/p_3, p_2/p_3) when p_3 != 0.",
    )
    assert not res_back["ok"]
    assert any(e["code"] == "unwrapped_math" and e["field"] == "back" for e in res_back["errors"])


def test_non_atomic_compound_and_relational_fronts_rejected():
    bad_fronts = [
        r"For an ideal pinhole camera, write the $3 \times 3$ intrinsic matrix $K$ and name each entry with its unit.",
        r"In $X_C = R X_W + t$, what are the shape, role, and units of $R$, $t$, and $[R \mid t]$?",
        r"Write the $4 \times 4$ rigid transform $T \in \mathrm{SE}(3)$ and its inverse.",
        r"In an ideal pinhole camera, why does one image fix proportions but not absolute size?",
        r"Does a far point disappear because it is far? What limits visibility?",
    ]
    for front in bad_fronts:
        res = lint_flashcard(front, "- Short bullet answer.")
        assert not res["ok"], f"expected failure for: {front}"
        assert any(e["code"] == "non_atomic_front" for e in res["errors"]), f"missing non_atomic_front for: {front}"


def test_back_scannability_and_bullet_limit():
    wall = (
        "This is a very long dense prose explanation that keeps going on and on without any line breaks "
        "or bullet list formatting so when the learner flips the card during a five second Anki review "
        "they have to read a miniature essay instead of scanning a crisp direct answer and two quick "
        "supporting bullets for units and traps."
    )
    res_wall = lint_flashcard("Define the pinhole principal point $(c_x, c_y)$.", wall)
    assert not res_wall["ok"]
    assert any(e["code"] == "back_not_scannable" for e in res_wall["errors"])

    too_many_bullets = "\n".join(f"- Fact {i}" for i in range(1, 7))
    res_bullets = lint_flashcard("Define the pinhole principal point $(c_x, c_y)$.", too_many_bullets)
    assert not res_bullets["ok"]
    assert any(e["code"] == "non_atomic_back" for e in res_bullets["errors"])


def test_cli_json_batch_mode():
    batch = [
        {
            "id": "anki-good",
            "front": r"For compatible matrices $A$ and $B$, what is $(AB)^\top$?",
            "back": "$$(AB)^\\top = B^\\top A^\\top$$\n\n- Order reverses under transposition.",
        },
        {
            "id": "anki-bad",
            "front": "Notation used here: what is X_C?",
            "back": "Camera point.",
        },
    ]
    res = _run_lint("--json", "@-", stdin_text=json.dumps(batch))
    assert res.returncode == 1
    data = json.loads(res.stdout)
    assert data["ok"] is False
    assert data["checked"] == 2
    assert data["failed"] == 1
    assert data["results"][0]["ok"] is True
    assert data["results"][1]["ok"] is False

    ok_res = _run_lint("--json", "@-", stdin_text=json.dumps([batch[0]]))
    assert ok_res.returncode == 0
    assert json.loads(ok_res.stdout)["ok"] is True
