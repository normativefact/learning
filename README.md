# learnharness

A tutoring engine for learning math and statistics with the CLI agents you already pay for (Claude Code, Codex, Antigravity). No API keys or per-token costs.

The engine is a local MCP server. It decides what you learn next and how (worked examples, productive failure, fading, analysis questions), stores answer keys out of your sight, and has a *different* model grade your answers. The CLI agent only writes content to the engine's briefs. You read and answer in Obsidian.

Design: [docs/DESIGN.md](docs/DESIGN.md). Code map: [docs/CODEMAP.md](docs/CODEMAP.md).

## Status

Prototype (v0). Tested end to end with a mock grader and over the real MCP stdio protocol. Not yet tested with a live Claude Code session or real graders. Codex and Antigravity configs are written but untested.

## Quick start

Enter the dev environment with [devenv](https://devenv.sh/) (which sets up Python 3.11+ and syncs dependencies via `uv` automatically):

```bash
devenv shell                          # or use direnv; without devenv: uv sync
learn init-vault ~/LearningVault --grader codex --grader claude
learn try-grader codex                # check the grader CLI answers in the right format
cd ~/LearningVault && claude          # then type /learn
```

1. Open `~/LearningVault` in Obsidian.
2. In Claude Code, type `/learn`. The activity appears in `sessions/<today>.md`.
3. Write your answer between the markers under **Your answer**. End with `Final answer: ...` when there is one.
4. Type `/grade`. Feedback appears under your answer, with the worked solution folded below it.

Pick a grader from a different model family than the CLI you tutor in (for example, tutor in Claude Code and grade with Codex).

## Commands

| Command | Does |
| --- | --- |
| `learn init-vault PATH` | Writes AGENTS.md, CLAUDE.md, MCP configs for Claude Code, Codex and Antigravity, and `learn.toml` |
| `learn serve --vault PATH` | Runs the MCP server (the CLIs start this for you) |
| `learn status --vault PATH` | Prints progress per topic |
| `learn courses` | Lists courses |
| `learn try-grader NAME` | Sends a test answer to a grader CLI and checks the reply |

## Development

Inside `devenv shell`, `uv` automatically installs the `dev` extra (`pytest`):

```bash
pytest                                # or `devenv test` from outside the shell
```

Without `devenv`:

```bash
uv sync --all-extras && uv run pytest
```

Agents working on the code: start with [AGENTS.md](AGENTS.md).
