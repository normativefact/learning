"""Tests for scripts/render_drill.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "render_drill.py"


def _run(*args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


def test_render_drill_generates_t3_compliant_interactive_html(tmp_path: Path) -> None:
    spec = {
        "subtitle": "Barebones warmup before 3D rotations",
        "questions": [
            {
                "tier": "1 · Mechanics",
                "type": "numeric",
                "prompt": r"Compute the dot product $(2, 3) \cdot (4, 1)$.",
                "answer": "11",
                "hint": r"Multiply matching entries and add: $2\cdot 4 + 3\cdot 1$.",
                "solution": r"$2\cdot 4 + 3\cdot 1 = 8 + 3 = 11$.",
            },
            {
                "tier": "2 · Twists",
                "type": "vector",
                "prompt": r"Multiply $\begin{pmatrix} 1 & 0 \\ 0 & -1 \end{pmatrix} \begin{pmatrix} 3 \\ 5 \end{pmatrix}$.",
                "answer": "(3, -5)",
                "solution": r"Row 1 gives $3$; row 2 flips the sign to $-5$, giving $(3, -5)$.",
            },
            {
                "tier": "3 · Bridge",
                "type": "choice",
                "prompt": r"If $\mathbf{a} \cdot \mathbf{b} = 0$ for nonzero vectors, what is the angle between them?",
                "choices": ["0°", "45°", "90°", "180°"],
                "answer": 2,
                "solution": r"Zero dot product means perpendicular ($90^\circ$).",
            },
            {
                "tier": "3 · Bridge",
                "type": "self_check",
                "tag": "transpose order",
                "prompt": r"State the transpose rule for a matrix product $(AB)^\top$.",
                "solution": r"$(AB)^\top = B^\top A^\top$ (order reverses).",
            },
        ],
    }

    res = _run(
        "--id",
        "linalg-basics-demo",
        "--title",
        "Barebones Linear Algebra Warmup",
        "--concept",
        "math:matrix-vector-3x3",
        "--out-dir",
        str(tmp_path),
        stdin_text=json.dumps(spec),
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["id"] == "linalg-basics-demo"
    assert out["concept"] == "math:matrix-vector-3x3"
    assert out["question_count"] == 4
    assert out["tiers"] == ["1 · Mechanics", "2 · Twists", "3 · Bridge"]

    html_path = Path(out["html_path"])
    assert html_path.exists()
    content = html_path.read_text(encoding="utf-8")

    # Must respect T3 Code html_render rules (theme variables, no vh / height:100% / body bg)
    assert "var(--foreground" in content
    assert "var(--card" in content
    assert "var(--primary" in content
    assert "100vh" not in content
    assert "height: 100%" not in content
    assert "height:100%" not in content
    assert "katex.min.css" in content
    assert "Barebones Linear Algebra Warmup" in content
    assert "math:matrix-vector-3x3" in content
    assert "transpose order" in content


def test_render_drill_rejects_invalid_id_and_empty_spec(tmp_path: Path) -> None:
    bad_id = _run(
        "--id",
        "../escape",
        "--out-dir",
        str(tmp_path),
        stdin_text=json.dumps([{"type": "numeric", "prompt": "1+1?", "answer": "2"}]),
    )
    assert bad_id.returncode == 1
    assert json.loads(bad_id.stderr)["code"] == "ValueError"

    empty = _run(
        "--id",
        "empty-test",
        "--out-dir",
        str(tmp_path),
        stdin_text=json.dumps({"questions": []}),
    )
    assert empty.returncode == 1
    assert json.loads(empty.stderr)["code"] == "ValueError"

    bad_choice = _run(
        "--id",
        "bad-choice",
        "--out-dir",
        str(tmp_path),
        stdin_text=json.dumps(
            [{"type": "choice", "prompt": "Pick one", "choices": ["A", "B"], "answer": 5}]
        ),
    )
    assert bad_choice.returncode == 1
    assert json.loads(bad_choice.stderr)["code"] == "ValueError"
