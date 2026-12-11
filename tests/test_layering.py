"""Enforce the import layering described in AGENTS.md."""

import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "src" / "learnharness"
ALLOWED = {
    "model": {"model"},
    "pedagogy": {"model", "pedagogy"},
    "checking": {"model", "checking"},
    "notes": {"model", "notes"},
    "grading": {"model", "grading"},
    "discovery": {"model", "grading", "discovery"},
    "store": {"model", "store"},
    "proto": {"model", "pedagogy", "notes", "discovery", "store", "proto"},  # entry-point layer, like cli
}


def _layers_imported(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("learnharness."):
            out.add(node.module.split(".")[1])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("learnharness."):
                    out.add(alias.name.split(".")[1])
    return out


def test_lower_layers_only_import_downwards():
    problems = []
    for layer, allowed in ALLOWED.items():
        for f in (PKG / layer).rglob("*.py"):
            bad = _layers_imported(f) - allowed
            if bad:
                problems.append(f"{f.relative_to(PKG)} imports {sorted(bad)}")
    assert not problems, "\n".join(problems)
