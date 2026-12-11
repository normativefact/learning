"""The discovery prompt (discovery_prompt.md) and the repair prompt.

cf. parse.py (reads the reply), verify.py (checks every source).
"""

from __future__ import annotations

from importlib.resources import files


def _template() -> str:
    return files("learnharness.discovery").joinpath("discovery_prompt.md").read_text(encoding="utf-8")


def build_discovery_prompt(subject: str, syllabus: str | None = None) -> str:
    if syllabus:
        block = "The learner already has this syllabus. Take the topics from it:\n\n<syllabus>\n" + syllabus.strip() + "\n</syllabus>"
        step = "Turn the syllabus above into topics (5 to 15). Do not search for another syllabus."
    else:
        block = ""
        step = "Find a syllabus or table of contents for the subject (an exam board specification, a university course outline, a textbook contents page) and turn it into topics (5 to 15)."
    return _template().format(subject=subject.strip(), syllabus_block=block, syllabus_step=step)


def build_repair_prompt(previous_reply: str, problem: str) -> str:
    return (
        "The JSON course you produced is invalid:\n\n"
        f"{problem}\n\n"
        "Fix only what is needed (prerequisite ids, cycles, duplicate ids, kinds) and reply with the "
        "complete corrected JSON object in the same format and nothing else. Do not search the web.\n\n"
        f"Your previous reply:\n\n{previous_reply}"
    )
