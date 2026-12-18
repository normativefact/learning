"""Tests for scripts/render_diagram.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "render_diagram.py"


def _run_diagram(*args: str, stdin_code: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin_code,
        text=True,
        capture_output=True,
        check=False,
    )


def test_render_diagram_2d_latex_geometry_and_caption(tmp_path: Path) -> None:
    code = """
style_geometry_axes(ax, xlim=(-0.5, 5.0), ylim=(-0.8, 3.0), xlabel=r"$Z$", ylabel=r"$X$")
ax.plot([0, 4], [0, 2], color=PALETTE["amber"], lw=2)
draw_right_angle(ax, (2, 0), (-1, 0), (0, 1), size=0.2, color=PALETTE["green"])
draw_angle_arc(ax, (0, 0), (1, 0), (4, 2), radius=0.8, label=r"$\\alpha$", color=PALETTE["amber"])
draw_dimension(ax, (0, -0.4), (2, -0.4), r"$f$", color=PALETTE["green"])
"""
    res = _run_diagram(
        "--id",
        "pinhole-unit-test",
        "--out-dir",
        str(tmp_path),
        "--title",
        r"Pinhole geometry ($x_i = f X / Z$)",
        "--caption",
        r"$\triangle OAQ \sim \triangle OBP$",
        "--code",
        "@-",
        stdin_code=code,
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    png = Path(data["png_path"])
    svg = Path(data["svg_path"])
    assert png.exists() and png.stat().st_size > 2000
    assert svg.exists() and "<svg" in svg.read_text(encoding="utf-8")
    assert data["saved_to_vault"] is False
    assert data["obsidian_embed"] is None
    assert data["chat_embed"].startswith("![Pinhole geometry")
    with Image.open(png) as im:
        assert im.size == (data["width_px"], data["height_px"])
        assert im.size[0] > 400 and im.size[1] > 200

    # Opt-in promotion into vault assets without re-rendering
    vault_assets = tmp_path / "assets"
    promoted = _run_diagram(
        "--id",
        "pinhole-unit-test",
        "--out-dir",
        str(tmp_path),
        "--save-existing",
        "--save-dir",
        str(vault_assets),
    )
    assert promoted.returncode == 0, promoted.stderr
    pdata = json.loads(promoted.stdout)
    assert pdata["saved_to_vault"] is True
    assert pdata["obsidian_embed"] == "![[assets/pinhole-unit-test.svg]]"
    assert (vault_assets / "pinhole-unit-test.svg").exists()


def test_render_diagram_light_theme_and_invalid_id(tmp_path: Path) -> None:
    vault_assets = tmp_path / "assets"
    res = _run_diagram(
        "--id",
        "curve-light",
        "--out-dir",
        str(tmp_path),
        "--save",
        "--save-dir",
        str(vault_assets),
        "--theme",
        "light",
        "--code",
        "x = np.linspace(0, 2*np.pi, 50); ax.plot(x, np.cos(x), color=PALETTE['blue']); ax.set_xlabel(r'$\\theta$')",
    )
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["theme"] == "light"
    assert data["saved_to_vault"] is True
    assert data["obsidian_embed"] == "![[assets/curve-light.svg]]"
    assert Path(data["png_path"]).exists()
    assert (vault_assets / "curve-light.svg").exists()

    bad = _run_diagram("--id", "../escape", "--out-dir", str(tmp_path), "--code", "ax.plot([0,1],[0,1])")
    assert bad.returncode == 1
    assert json.loads(bad.stderr)["code"] == "ValueError"
