"""One-shot item generation: the engine has a writer model produce the item, not the session agent.

The writer is called from a neutral directory with the activity brief, the one-shot
contract and unused question-bank entries (cf. pedagogy/briefs.py). Its JSON reply is
parsed and validated; on invalid output it gets one retry with the error shown.
Then the check is built (cf. checkscript.py). The answer key never reaches the session agent.
cf. engine/service.py (caller, registers the item), grading/mock.py (the offline writer).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from learnharness.engine.checkscript import build_check
from learnharness.engine.errors import TutorError
from learnharness.engine.validate import validate_content
from learnharness.grading.runners import Runner, RunnerError
from learnharness.grading.schema import extract_json
from learnharness.model.activities import ActivitySpec, CheckSpec
from learnharness.model.sources import TIER_MODEL, BankEntry, Source
from learnharness.model.topics import Topic
from learnharness.pedagogy.briefs import render_writer_prompt

MAX_BANK_OFFERED = 5


class GenerationError(TutorError):
    pass


@dataclass
class Generated:
    content_md: str
    reference_solution: str
    rubric: str
    check: CheckSpec
    hints: list[str]
    question_type: str
    solo_level: int
    transfer: str
    rubric_tier: int
    sources: list[Source]
    bank_id: str | None
    log: list[str] = field(default_factory=list)
    probe_id: str | None = None


def _str(d: dict, key: str) -> str:
    v = d.get(key)
    return "" if v is None else str(v)


def _parse(reply: str, spec: ActivitySpec, topic: Topic, bank: list[BankEntry]) -> dict:
    """Return the validated fields. Raise ValueError/TutorError with a message the writer can act on."""
    d = extract_json(reply)
    if not isinstance(d, dict):
        raise ValueError("the reply is not a JSON object")
    validate_content(spec, _str(d, "content_md"), _str(d, "reference_solution"), _str(d, "rubric"))
    ct = _str(d, "check_type") or "none"
    if ct not in ("none", "symbolic", "numeric", "script"):
        raise ValueError("check_type must be 'none', 'symbolic', 'numeric' or 'script'")
    if ct != "none" and not _str(d, "final_answer").strip():
        raise ValueError(f"check_type {ct!r} needs a final_answer")
    wrong = d.get("wrong_answers") or []
    if not isinstance(wrong, list):
        raise ValueError("wrong_answers must be a list of strings")
    if ct == "script" and not (2 <= len(wrong) <= 4):
        raise ValueError("wrong_answers must have 2 to 4 entries when check_type is 'script'")
    hints = d.get("hints") or []
    if not isinstance(hints, list):
        raise ValueError("hints must be a list of strings")
    if not hints:
        raise ValueError("hints must have 1 to 3 entries")
    probe_id = d.get("probe_id")
    if probe_id is not None and not isinstance(probe_id, str):
        raise ValueError("probe_id must be a string or null")
    return d


def _fields(d: dict, topic: Topic, bank: list[BankEntry], checker: Runner | None, log: list[str],
            tier_view: dict | None = None) -> Generated:
    check = build_check(checker, _str(d, "check_type") or "none", _str(d, "final_answer"), d.get("tolerance"),
                        _str(d, "check_description"), [str(w) for w in d.get("wrong_answers") or []][:4], log)
    entry = next((e for e in bank if e.id == _str(d, "bank_id")), None)
    if _str(d, "bank_id") and entry is None:
        log.append(f"bank_id {_str(d, 'bank_id')!r} was not offered; treated as a model-written item")
    if entry:  # the engine, not the writer, decides what counts as a published scheme
        tier, sources = entry.tier, list(entry.sources)
    else:
        tier = TIER_MODEL
        sources = [Source.from_dict(s) for s in d.get("sources") or [] if isinstance(s, dict) and s.get("url")]
        if sources:
            log.append("sources cited by the writer were not verified")
    qt = _str(d, "question_type")
    if qt and qt not in {q.id for q in topic.question_types}:
        log.append(f"question_type {qt!r} is not one of the topic's; cleared")
        qt = ""
    try:
        solo = int(d.get("solo_level") or 0)
    except (TypeError, ValueError):
        solo = 0
    transfer = _str(d, "transfer")
    probe_id = _str(d, "probe_id").strip() or None
    if probe_id is not None:
        probes = ((tier_view or {}).get("tier") or {}).get("probes") or []
        allowed = {p.get("id") for p in probes if isinstance(p, dict) and p.get("id")}
        if tier_view is None or probe_id not in allowed:
            log.append(f"probe_id {probe_id!r} is not one of this tier's probes; cleared")
            probe_id = None
    return Generated(
        _str(d, "content_md"), _str(d, "reference_solution"), _str(d, "rubric"), check,
        [str(h) for h in d.get("hints") or []][:3], qt, solo if 1 <= solo <= 4 else 0,
        transfer if transfer in ("none", "near", "far") else "none", tier, sources, entry.id if entry else None, log,
        probe_id,
    )


def generate_item(
    writer: Runner, checker: Runner | None, spec: ActivitySpec, topic: Topic, prereq_titles: list[str],
    bank: list[BankEntry], tier_view: dict | None = None,
) -> Generated:
    from learnharness.model.activities import ActivityKind

    offered = bank[:MAX_BANK_OFFERED]
    prompt = render_writer_prompt(ActivityKind(spec.kind), topic, spec.fade_level, prereq_titles, spec.context,
                                  offered, tier_view=tier_view)
    problem = ""
    for attempt in (1, 2):
        ask = prompt if not problem else (
            prompt + f"\n\nYour previous reply was rejected: {problem}\nReply again with the corrected JSON object only."
        )
        try:
            d = _parse(writer.run(ask), spec, topic, offered)
        except (RunnerError, ValueError, TutorError) as exc:
            problem = str(exc)
            continue
        log = [f"written by {writer.name}" + (" after one retry" if attempt == 2 else "")]
        return _fields(d, topic, offered, checker, log, tier_view)
    raise GenerationError(f"The writer ({writer.name}) failed twice: {problem}")
