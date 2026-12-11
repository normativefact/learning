"""Grading by a separate model, called through a CLI's one-shot mode.
Imports model/ only.

- prompt.py           builds the grader prompt from grader_prompt.md
- runners.py          runs `claude -p`, `codex exec`, `agy -p` (or a mock) as subprocesses
- schema.py           parses and validates the grader's JSON
- grader.py           one grading pass with fallbacks; combines the code check and the LLM verdict
"""
