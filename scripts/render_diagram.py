#!/usr/bin/env python3
"""Render LaTeX-styled (Computer Modern mathtext) geometry & math diagrams.

Writes both a crisp `.png` (for inline T3 Code chat embedding) and `.svg`
(for Obsidian vault embedding, with glyph paths baked in so Computer Modern
math renders identically everywhere).

Example usage (run from LearningVault/):
    uv run --project .. python ../scripts/render_diagram.py \
        --id t1-a1-pinhole-triangles \
        --title "Pinhole projection from similar right triangles" \
        --code @- <<'PY'
    O, A, Q = np.array([0.0, 0.0]), np.array([2.0, 0.0]), np.array([2.0, 0.7])
    ...
    PY
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as patches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$")
DEFAULT_TMP_DIR = Path("/tmp/study-diagrams")

PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#11161d",
        "panel": "#171e28",
        "fg": "#e6edf3",
        "muted": "#8b949e",
        "grid": "#2a3441",
        "blue": "#58a6ff",
        "green": "#3fb950",
        "amber": "#f0b429",
        "red": "#f85149",
        "purple": "#bc8cff",
        "cyan": "#39c5cf",
    },
    "light": {
        "bg": "#ffffff",
        "panel": "#f6f8fa",
        "fg": "#1f2328",
        "muted": "#59636e",
        "grid": "#d8dee4",
        "blue": "#0969da",
        "green": "#1a7f37",
        "amber": "#b35900",
        "red": "#cf222e",
        "purple": "#8250df",
        "cyan": "#0e7490",
    },
}


def _unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=float)
    norm = float(np.linalg.norm(arr))
    if norm == 0.0:
        raise ValueError("direction vector must be non-zero")
    return arr / norm


def draw_right_angle(
    ax: Any,
    vertex: tuple[float, float] | np.ndarray,
    dir1: tuple[float, float] | np.ndarray,
    dir2: tuple[float, float] | np.ndarray,
    size: float = 0.28,
    color: str | None = None,
    lw: float = 1.3,
) -> None:
    """Draw an exact perpendicular right-angle corner at `vertex`."""
    v = np.asarray(vertex, dtype=float)
    u1 = _unit(np.asarray(dir1, dtype=float)) * size
    u2 = _unit(np.asarray(dir2, dtype=float)) * size
    pts = np.vstack([v + u1, v + u1 + u2, v + u2])
    ax.plot(pts[:, 0], pts[:, 1], color=color or "#8b949e", lw=lw, solid_joinstyle="miter")


def draw_angle_arc(
    ax: Any,
    vertex: tuple[float, float] | np.ndarray,
    dir1: tuple[float, float] | np.ndarray,
    dir2: tuple[float, float] | np.ndarray,
    radius: float = 0.65,
    label: str | None = None,
    label_scale: float = 1.4,
    color: str | None = None,
    lw: float = 1.5,
    fontsize: float = 12,
) -> None:
    """Draw the smaller angle arc between `dir1` and `dir2` at `vertex`."""
    v = np.asarray(vertex, dtype=float)
    a1 = math.degrees(math.atan2(dir1[1], dir1[0])) % 360.0
    a2 = math.degrees(math.atan2(dir2[1], dir2[0])) % 360.0
    diff = (a2 - a1) % 360.0
    if diff > 180.0:
        a1, a2 = a2, a1
        diff = 360.0 - diff
    arc = patches.Arc(
        (v[0], v[1]),
        width=2.0 * radius,
        height=2.0 * radius,
        angle=0.0,
        theta1=a1,
        theta2=a1 + diff,
        color=color or "#f0b429",
        lw=lw,
    )
    ax.add_patch(arc)
    if label:
        mid_rad = math.radians(a1 + diff / 2.0)
        lx = v[0] + radius * label_scale * math.cos(mid_rad)
        ly = v[1] + radius * label_scale * math.sin(mid_rad)
        ax.text(
            lx,
            ly,
            label,
            color=color or "#f0b429",
            fontsize=fontsize,
            ha="center",
            va="center",
        )


def draw_arrow(
    ax: Any,
    start: tuple[float, float] | np.ndarray,
    end: tuple[float, float] | np.ndarray,
    label: str | None = None,
    label_pos: float = 0.5,
    offset_pts: tuple[float, float] = (0.0, 9.0),
    color: str | None = None,
    lw: float = 1.8,
    style: str = "-|>",
    mutation_scale: float = 13.0,
    fontsize: float = 11.5,
) -> None:
    """Draw a vector or directed segment with an optional offset math label."""
    s = np.asarray(start, dtype=float)
    e = np.asarray(end, dtype=float)
    c = color or "#58a6ff"
    arrow = patches.FancyArrowPatch(
        (s[0], s[1]),
        (e[0], e[1]),
        arrowstyle=style,
        mutation_scale=mutation_scale,
        color=c,
        lw=lw,
        shrinkA=0,
        shrinkB=0,
    )
    ax.add_patch(arrow)
    if label:
        p = s + (e - s) * label_pos
        ax.annotate(
            label,
            xy=(p[0], p[1]),
            xytext=offset_pts,
            textcoords="offset points",
            color=c,
            fontsize=fontsize,
            ha="center",
            va="center",
        )


def draw_dimension(
    ax: Any,
    start: tuple[float, float] | np.ndarray,
    end: tuple[float, float] | np.ndarray,
    label: str,
    offset_pts: tuple[float, float] = (0.0, -13.0),
    color: str | None = None,
    lw: float = 1.2,
    fontsize: float = 11.5,
) -> None:
    """Draw a double-headed dimension bar (`<->`) with a centered label."""
    draw_arrow(
        ax,
        start,
        end,
        label=label,
        label_pos=0.5,
        offset_pts=offset_pts,
        color=color,
        lw=lw,
        style="<|-|>",
        mutation_scale=10.5,
        fontsize=fontsize,
    )


def style_geometry_axes(
    ax: Any,
    xlim: tuple[float, float],
    ylim: tuple[float, float],
    xlabel: str | None = None,
    ylabel: str | None = None,
    equal: bool = True,
    palette: dict[str, str] | None = None,
) -> None:
    """Clean textbook geometry canvas: hides spines, draws axis arrows through origin."""
    pal = palette or PALETTES["dark"]
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    if equal:
        ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    # Draw clean axes if origin is within bounds
    if ylim[0] <= 0 <= ylim[1]:
        draw_arrow(
            ax,
            (xlim[0], 0.0),
            (xlim[1], 0.0),
            color=pal["muted"],
            lw=1.3,
            mutation_scale=11.0,
        )
        if xlabel:
            ax.annotate(
                xlabel,
                xy=(xlim[1], 0.0),
                xytext=(6, 0),
                textcoords="offset points",
                color=pal["fg"],
                fontsize=12.5,
                ha="left",
                va="center",
            )
    if xlim[0] <= 0 <= xlim[1]:
        draw_arrow(
            ax,
            (0.0, ylim[0]),
            (0.0, ylim[1]),
            color=pal["muted"],
            lw=1.3,
            mutation_scale=11.0,
        )
        if ylabel:
            ax.annotate(
                ylabel,
                xy=(0.0, ylim[1]),
                xytext=(0, 6),
                textcoords="offset points",
                color=pal["fg"],
                fontsize=12.5,
                ha="center",
                va="bottom",
            )


def _configure_style(theme: str) -> dict[str, str]:
    pal = PALETTES[theme]
    plt.rcParams.update(
        {
            "mathtext.fontset": "cm",
            "font.family": "serif",
            "font.serif": ["STIXGeneral", "DejaVu Serif", "Computer Modern Roman"],
            "svg.fonttype": "path",
            "figure.facecolor": pal["bg"],
            "axes.facecolor": pal["bg"],
            "axes.edgecolor": pal["muted"],
            "axes.labelcolor": pal["fg"],
            "text.color": pal["fg"],
            "xtick.color": pal["muted"],
            "ytick.color": pal["muted"],
            "grid.color": pal["grid"],
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "axes.titlesize": 13,
            "axes.labelsize": 11.5,
            "legend.facecolor": pal["panel"],
            "legend.edgecolor": pal["grid"],
        }
    )
    return pal


def promote_diagram(
    *,
    diagram_id: str,
    src_dir: Path = DEFAULT_TMP_DIR,
    save_dir: Path = Path("assets"),
) -> dict[str, Any]:
    if not SAFE_ID_RE.match(diagram_id):
        raise ValueError(f"invalid --id '{diagram_id}': use alphanumeric, '.', '_', '-' only")
    src_svg = src_dir.resolve() / f"{diagram_id}.svg"
    if not src_svg.exists():
        raise FileNotFoundError(f"ephemeral diagram not found: {src_svg}")
    save_dir = save_dir.resolve()
    save_dir.mkdir(parents=True, exist_ok=True)
    dst_svg = save_dir / f"{diagram_id}.svg"
    tmp_dst = save_dir / f".tmp-{diagram_id}.svg"
    shutil.copy2(src_svg, tmp_dst)
    os.replace(tmp_dst, dst_svg)
    rel_svg = f"{save_dir.name}/{diagram_id}.svg"
    return {
        "id": diagram_id,
        "saved_to_vault": True,
        "svg_path": str(dst_svg),
        "obsidian_embed": f"![[{rel_svg}]]",
    }


def render_diagram(
    *,
    diagram_id: str,
    code: str,
    out_dir: Path = DEFAULT_TMP_DIR,
    save: bool = False,
    save_dir: Path = Path("assets"),
    theme: str = "dark",
    width: float = 7.4,
    height: float = 4.0,
    dpi: int = 180,
    title: str | None = None,
    caption: str | None = None,
    projection: str = "2d",
) -> dict[str, Any]:
    if not SAFE_ID_RE.match(diagram_id):
        raise ValueError(f"invalid --id '{diagram_id}': use alphanumeric, '.', '_', '-' only")
    if theme not in PALETTES:
        raise ValueError(f"unsupported theme: {theme}")

    pal = _configure_style(theme)
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(width, height), facecolor=pal["bg"])
    if projection == "3d":
        ax = fig.add_subplot(111, projection="3d")
        ax.set_facecolor(pal["bg"])
    else:
        ax = fig.add_subplot(111)
        ax.set_facecolor(pal["bg"])

    if title:
        ax.set_title(title, color=pal["fg"], pad=12, fontweight="normal")

    namespace: dict[str, Any] = {
        "__builtins__": __builtins__,
        "math": math,
        "np": np,
        "plt": plt,
        "patches": patches,
        "fig": fig,
        "ax": ax,
        "PALETTE": pal,
        "draw_right_angle": draw_right_angle,
        "draw_angle_arc": draw_angle_arc,
        "draw_arrow": draw_arrow,
        "draw_dimension": draw_dimension,
        "style_geometry_axes": lambda ax_obj, xlim, ylim, xlabel=None, ylabel=None, equal=True: style_geometry_axes(
            ax_obj, xlim, ylim, xlabel=xlabel, ylabel=ylabel, equal=equal, palette=pal
        ),
    }

    try:
        exec(compile(code, f"<diagram:{diagram_id}>", "exec"), namespace)
        if caption:
            fig.text(
                0.5,
                0.01,
                caption,
                color=pal["fg"],
                fontsize=11.5,
                ha="center",
                va="top",
                bbox=dict(
                    boxstyle="round,pad=0.45",
                    facecolor=pal["panel"],
                    edgecolor=pal["grid"],
                    lw=1.0,
                ),
            )
        png_path = out_dir / f"{diagram_id}.png"
        svg_path = out_dir / f"{diagram_id}.svg"
        tmp_png = out_dir / f".tmp-{diagram_id}.png"
        tmp_svg = out_dir / f".tmp-{diagram_id}.svg"

        fig.savefig(tmp_png, dpi=dpi, bbox_inches="tight", pad_inches=0.2, facecolor=pal["bg"])
        fig.savefig(tmp_svg, bbox_inches="tight", pad_inches=0.2, facecolor=pal["bg"])
        os.replace(tmp_png, png_path)
        os.replace(tmp_svg, svg_path)
    finally:
        plt.close(fig)

    with Image.open(png_path) as im:
        width_px, height_px = im.size

    saved_svg_path: str | None = None
    obsidian_embed: str | None = None
    if save:
        promoted = promote_diagram(diagram_id=diagram_id, src_dir=out_dir, save_dir=save_dir)
        saved_svg_path = promoted["svg_path"]
        obsidian_embed = promoted["obsidian_embed"]

    alt = title or diagram_id
    return {
        "id": diagram_id,
        "theme": theme,
        "png_path": str(png_path),
        "svg_path": saved_svg_path or str(svg_path),
        "saved_to_vault": save,
        "obsidian_embed": obsidian_embed,
        "chat_embed": f"![{alt}]({png_path})",
        "width_px": width_px,
        "height_px": height_px,
    }


def _read_code(code_arg: str | None, code_file: str | None) -> str:
    if code_file:
        return Path(code_file).read_text(encoding="utf-8")
    if code_arg == "@-":
        return sys.stdin.read()
    if code_arg:
        return code_arg
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise ValueError("provide plotting code via --code @-, --code '<py>', or --code-file <path>")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Render ephemeral Computer Modern LaTeX-styled diagrams (opt-in save to Obsidian)"
    )
    p.add_argument("--id", required=True, help="Diagram slug")
    p.add_argument(
        "--out-dir",
        default=str(DEFAULT_TMP_DIR),
        help=f"Ephemeral render directory (default: {DEFAULT_TMP_DIR})",
    )
    p.add_argument(
        "--save",
        action="store_true",
        help="Also copy <id>.svg into --save-dir for Obsidian (opt-in only)",
    )
    p.add_argument(
        "--save-existing",
        action="store_true",
        help="Promote an already-rendered ephemeral <out-dir>/<id>.svg into --save-dir without re-rendering",
    )
    p.add_argument(
        "--save-dir",
        default="assets",
        help="Obsidian destination directory when --save or --save-existing is set (default: assets)",
    )
    p.add_argument("--theme", choices=("dark", "light"), default="dark")
    p.add_argument("--width", type=float, default=7.4, help="Figure width in inches")
    p.add_argument("--height", type=float, default=4.0, help="Figure height in inches")
    p.add_argument("--dpi", type=int, default=180, help="PNG resolution")
    p.add_argument("--title", default=None, help="Optional figure title (supports LaTeX $...$)")
    p.add_argument("--caption", default=None, help="Optional equation/summary box placed cleanly below the axes")
    p.add_argument("--projection", choices=("2d", "3d"), default="2d")
    p.add_argument("--code", default=None, help="Inline Python snippet or '@-' for stdin")
    p.add_argument("--code-file", default=None, help="Path to Python plotting snippet")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.save_existing:
            result = promote_diagram(
                diagram_id=args.id,
                src_dir=Path(args.out_dir),
                save_dir=Path(args.save_dir),
            )
        else:
            code = _read_code(args.code, args.code_file)
            result = render_diagram(
                diagram_id=args.id,
                code=code,
                out_dir=Path(args.out_dir),
                save=args.save,
                save_dir=Path(args.save_dir),
                theme=args.theme,
                width=args.width,
                height=args.height,
                dpi=args.dpi,
                title=args.title,
                caption=args.caption,
                projection=args.projection,
            )
    except Exception as exc:
        print(json.dumps({"error": str(exc), "code": type(exc).__name__}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
