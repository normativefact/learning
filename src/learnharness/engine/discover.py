"""`learn discover`: find a syllabus and real questions, verify the sources, write the course.

1. One call to the discovery runner (web search) returns a course and a source bank.
2. Every source URL is fetched and its excerpt looked up (cf. discovery/verify.py);
   failures are dropped and logged.
3. The course is written to <vault>/courses/<id>.yaml (the learner may edit it) and the
   bank to <state_dir>/sources/<id>.jsonl, outside the vault because it holds mark schemes.
If the course fails Course.validate(), one repair call is made, then discovery fails.
cf. engine/factory.py for how the CLI builds its inputs.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import yaml

from learnharness.discovery.fetch import Fetcher
from learnharness.discovery.parse import Discovery, parse_discovery, slugify
from learnharness.discovery.prompt import build_discovery_prompt, build_repair_prompt
from learnharness.discovery.verify import verify_sources
from learnharness.engine.errors import TutorError
from learnharness.grading.runners import Runner, RunnerError
from learnharness.model.sources import Source
from learnharness.store.courses import list_courses, parse_course
from learnharness.store.jsonio import write_text_atomic
from learnharness.store.repo import StateRepo


class DiscoveryError(TutorError):
    pass


@dataclass
class DiscoveryResult:
    course_id: str
    course_path: Path
    bank_path: Path
    summary: str


def _source_line(s: Source) -> str:
    return f"{s.title} ({s.url})" if s.title else s.url


def _course_yaml(d: Discovery, topic_sources: dict[str, list[Source]]) -> str:
    topics = []
    for t in d.course["topics"]:
        entry = {k: v for k, v in t.items() if k != "question_types" or v}
        entry["sources"] = [_source_line(s) for s in topic_sources.get(t["id"], [])]
        topics.append(entry)
    head = "# Written by `learn discover`. Edit freely before you start; cf. resources/courses/intro-probability.yaml.\n"
    return head + yaml.safe_dump({"id": d.course["id"], "title": d.course["title"], "topics": topics},
                                 sort_keys=False, allow_unicode=True, width=100)


def _parse_valid(reply: str) -> Discovery:
    """Parse the reply and check the course validates. Raise ValueError/KeyError/TypeError if not."""
    d = parse_discovery(reply)
    parse_course(_course_yaml(d, d.topic_sources))
    return d


def _get_discovery(runner: Runner, prompt: str) -> Discovery:
    try:
        reply = runner.run(prompt)
    except RunnerError as exc:
        raise DiscoveryError(f"The discovery runner failed: {exc}") from exc
    try:
        return _parse_valid(reply)
    except (ValueError, KeyError, TypeError) as first:
        problem = f"{type(first).__name__}: {first}"
    try:
        return _parse_valid(runner.run(build_repair_prompt(reply, problem)))
    except (RunnerError, ValueError, KeyError, TypeError) as second:
        raise DiscoveryError(
            f"Discovery returned a course that is not valid ({problem}), and one repair attempt failed "
            f"({type(second).__name__}: {second}). Nothing was written. Try again, or give a syllabus with --from."
        ) from second


def _unique_id(wanted: str, vault: Path) -> str:
    taken, cid, n = set(list_courses(vault)), wanted, 1
    while cid in taken:
        n += 1
        cid = f"{wanted}-{n}"
    return cid


def run_discovery(
    vault: Path, repo: StateRepo, runner: Runner, fetcher: Fetcher, subject: str, syllabus: str | None = None
) -> DiscoveryResult:
    d = _get_discovery(runner, build_discovery_prompt(subject, syllabus))
    renamed = _unique_id(slugify(d.course["id"]), vault)
    d.course["id"] = renamed
    topic_sources, bank, report = verify_sources(d.topic_sources, d.bank, fetcher)

    text = _course_yaml(d, topic_sources)
    course = parse_course(text)  # final check after sources were dropped
    course_path = vault / "courses" / f"{course.id}.yaml"
    write_text_atomic(course_path, text)
    repo.save_bank(course.id, bank)
    log = [*d.log, *report.log]
    bank_path = repo.paths.sources / f"{course.id}.jsonl"
    write_text_atomic(repo.paths.sources / f"{course.id}.discovery.log", "\n".join(log) + "\n")

    by_topic: dict[str, Counter] = {t: Counter() for t in course.topics}
    for e in bank:
        by_topic[e.topic_id][e.tier] += 1
    lines = [f"Course {course.id!r}: {len(course.topics)} topics.",
             f"Sources: {report.kept} kept, {report.dropped} dropped.", "Bank entries per topic (tier 1 = published mark scheme, 2 = worked solution):"]
    for tid, c in by_topic.items():
        lines.append(f"  {tid}: {sum(c.values())}" + (f"  (tier 1: {c[1]}, tier 2: {c[2]})" if c else ""))
    if log:
        lines += ["Dropped:", *(f"  {x}" for x in log)]
    lines += ["", f"Course file (edit before you start): {course_path}", f"Source bank (outside the vault): {bank_path}",
              f'To use it, set  course = "{course.id}"  in {vault / "learn.toml"}.']
    return DiscoveryResult(course.id, course_path, bank_path, "\n".join(lines))
