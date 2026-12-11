"""Markers that delimit an item and its answer area inside a session note.

HTML comments are hidden in Obsidian's reading view, so the learner sees a
clean page. The learner writes between ANSWER_START and ANSWER_END.
cf. render.py (writes them) and parse.py (reads them).
"""

import re


def item_marker(item_id: str, kind: str, topic_id: str) -> str:
    return f"<!-- item:{item_id} kind:{kind} topic:{topic_id} -->"


def answer_start(item_id: str) -> str:
    return f"<!-- answer:{item_id} -->"


def answer_end(item_id: str) -> str:
    return f"<!-- /answer:{item_id} -->"


def answer_region(item_id: str) -> re.Pattern[str]:
    return re.compile(
        re.escape(answer_start(item_id)) + r"(.*?)" + re.escape(answer_end(item_id)),
        re.DOTALL,
    )


def question_start(item_id: str) -> str:
    return f"<!-- question:{item_id} -->"


def question_end(item_id: str) -> str:
    return f"<!-- /question:{item_id} -->"


def question_region(item_id: str) -> re.Pattern[str]:
    return re.compile(
        re.escape(question_start(item_id)) + r"(.*?)" + re.escape(question_end(item_id)),
        re.DOTALL,
    )
