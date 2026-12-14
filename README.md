# learnharness

A tutoring engine for learning math and statistics with the CLI agents you already pay for (Claude Code, Codex, Antigravity, OpenCode). No API keys or per-token costs.

The engine is a local MCP server. It decides what you learn next and how (worked examples, productive failure, fading, analysis questions), stores answer keys out of your sight, and has a *different* model grade your answers. In one-shot mode (the default) the engine has a separate writer model produce each activity, so the CLI agent never sees an answer key; it only tells you where the note is. You read and answer in Obsidian.

Design: [docs/DESIGN.md](docs/DESIGN.md). Code map: [docs/CODEMAP.md](docs/CODEMAP.md). The separate knowledge database (`kb validate | project`): [docs/KNOWLEDGE_DB.md](docs/KNOWLEDGE_DB.md).

## Status

Prototype. Tested end to end with a mock model and over the real MCP stdio protocol; `learn smoke` checks the real CLIs. Not yet tested in a live Claude Code session (protocol: [docs/LIVE_SESSION_CHECKLIST.md](docs/LIVE_SESSION_CHECKLIST.md)). Codex and Antigravity configs are written but untested.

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
| `learn init-vault PATH` | Writes AGENTS.md, CLAUDE.md, MCP configs for Claude Code, Codex, Antigravity and OpenCode, commands, and `learn.toml` |
| `learn serve --vault PATH` | Runs the MCP server (the CLIs start this for you) |
| `learn status --vault PATH` | Prints progress per topic |
| `learn courses` | Lists courses |
| `learn try-grader NAME` | Sends a test answer to a grader CLI and checks the reply |
| `learn smoke [NAME ...] [--generate]` | Per runner: grading, empty output (retried under a pseudo-terminal), headless web search; times each. `--generate` also writes and times one item |
| `learn discover "SUBJECT" [--from FILE]` | Finds a syllabus and real questions with mark schemes on the web, verifies every source in code, writes `courses/<id>.yaml` in the vault and the source bank outside it |
| `learn proto init\|writer\|hint\|grader\|log\|cards` | Manual-prototype kit: fills prompts, copies them, keeps the note, times the activity, shapes the sheet row. No model calls. `pip install 'learnharness[proto]'` adds clipboard support |

## Settings

`learn.toml` in the vault: `graders`, `[generation]` (`mode`, `writer`, `checker_writer`), `[discovery]`, `[runners.<name>]` (`command`, `pty = true`), `[search_runners.<name>]`. See `src/learnharness/store/config.py`.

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
