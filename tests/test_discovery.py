"""Discovery: parsing, source verification with a fake fetcher, YAML output. No network."""

import json

import pytest

from learnharness.discovery.fetch import FetchError, bytes_to_text, html_to_text
from learnharness.discovery.parse import parse_discovery
from learnharness.discovery.verify import excerpt_found
from learnharness.engine.discover import DiscoveryError, run_discovery
from learnharness.grading.runners import RunnerError
from learnharness.store.courses import load_course
from learnharness.store.paths import StatePaths
from learnharness.store.repo import StateRepo

MS_TEXT = "Question 3. A fair die is rolled twice. Mark scheme: M1 for 6/36 or 1/6, A1 for the answer 1/6 oe."
GOOD_EXCERPT = "Mark scheme: M1 for 6/36 or 1/6, A1 for the answer 1/6 oe."


def reply(bank=None, topics=None):
    src = lambda url, ex: {"url": url, "title": "T", "kind": "syllabus", "excerpt": ex}  # noqa: E731
    return json.dumps({
        "course": {"id": "Dice Probability", "title": "Dice probability", "topics": topics or [
            {"id": "counting", "title": "Counting", "kind": "procedure", "prereqs": [], "summary": "s",
             "sources": [src("https://ok.example/syllabus", "counting outcomes of dice rolls in a fair experiment")],
             "question_types": [{"id": "two-dice", "description": "two dice"}]},
            {"id": "events", "title": "Events", "kind": "concept", "prereqs": ["counting"], "summary": "s",
             "sources": [src("https://gone.example/x", "this page does not exist anywhere really")]},
        ]},
        "bank": bank if bank is not None else [
            {"topic_id": "counting", "question": "Two dice are rolled. Find P(double six)?", "answer_material": "1/36", "tier": 1,
             "source": {"url": "https://ok.example/ms.pdf", "title": "Paper", "kind": "mark_scheme", "excerpt": GOOD_EXCERPT}},
            {"topic_id": "counting", "question": "Invented?", "answer_material": "42", "tier": 1,
             "source": {"url": "https://ok.example/ms.pdf", "title": "Paper", "kind": "mark_scheme",
                        "excerpt": "an excerpt that the page certainly does not contain"}},
            {"topic_id": "events", "question": "Q?", "answer_material": "A", "tier": 2,
             "sources": [{"url": "https://gone.example/x", "kind": "solution", "excerpt": "x" * 50}]},
            {"topic_id": "nope", "question": "Q?", "answer_material": "A", "tier": 2,
             "source": {"url": "https://ok.example/ms.pdf", "excerpt": GOOD_EXCERPT}},
        ],
    })


class FakeFetcher:
    def __init__(self):
        self.calls = []
        self.pages = {"https://ok.example/ms.pdf": MS_TEXT,
                      "https://ok.example/syllabus": "Syllabus. Counting Outcomes of dice rolls\nin a fair experiment."}

    def fetch(self, url):
        self.calls.append(url)
        if url not in self.pages:
            raise FetchError("HTTP 404")
        return self.pages[url]


class Canned:
    name = "canned"

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def run(self, prompt):
        self.prompts.append(prompt)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture
def repo(tmp_path):
    return StateRepo(StatePaths(tmp_path / "state"))


def test_parse_drops_unknown_topic_and_names_entries():
    d = parse_discovery("Here you go:\n```json\n" + reply() + "\n```")
    assert d.course["id"] == "dice-probability"
    assert [e.id for e in d.bank] == ["counting-1", "counting-2", "events-1"]
    assert any("unknown topic 'nope'" in line for line in d.log)
    assert d.bank[0].tier == 1 and d.bank[2].tier == 2


def test_discovery_keeps_verified_and_drops_failed_sources(tmp_path, repo):
    vault = tmp_path / "vault"
    fetcher = FakeFetcher()
    res = run_discovery(vault, repo, Canned(reply()), fetcher, "dice")
    course = load_course(res.course_id, vault)  # the written YAML validates and loads
    assert [t.id for t in course.ordered()] == ["counting", "events"]
    assert course.topics["counting"].question_types[0].id == "two-dice"
    assert len(course.topics["counting"].sources) == 1 and course.topics["events"].sources == ()
    bank = repo.load_bank(res.course_id)
    assert [e.id for e in bank] == ["counting-1"]  # fabricated excerpt and dead URL dropped, with their entries
    assert bank[0].sources[0].excerpt == GOOD_EXCERPT
    assert "2 kept, 3 dropped" in res.summary and "counting: 1  (tier 1: 1, tier 2: 0)" in res.summary
    assert "excerpt not found in page" in res.summary and "fetch failed (HTTP 404)" in res.summary
    assert "no surviving source" in res.summary and str(res.course_path) in res.summary
    assert fetcher.calls.count("https://ok.example/ms.pdf") == 1  # one fetch per URL


def test_bank_is_not_inside_the_vault(tmp_path, repo):
    vault = tmp_path / "vault"
    run_discovery(vault, repo, Canned(reply()), FakeFetcher(), "dice")
    assert not any("mark" in p.read_text().lower() for p in vault.rglob("*") if p.is_file())
    assert list((tmp_path / "state" / "sources").glob("*.jsonl"))


def test_existing_course_is_never_overwritten(tmp_path, repo):
    vault = tmp_path / "vault"
    a = run_discovery(vault, repo, Canned(reply()), FakeFetcher(), "dice")
    a.course_path.write_text(a.course_path.read_text() + "# my edit\n")
    b = run_discovery(vault, repo, Canned(reply()), FakeFetcher(), "dice")
    assert b.course_id == "dice-probability-2" and "# my edit" in a.course_path.read_text()


def test_invalid_course_gets_one_repair_then_succeeds(tmp_path, repo):
    bad = json.loads(reply())
    bad["course"]["topics"][1]["prereqs"] = ["missing-topic"]
    runner = Canned(json.dumps(bad), reply())
    res = run_discovery(tmp_path / "vault", repo, runner, FakeFetcher(), "dice")
    assert len(runner.prompts) == 2 and "unknown prerequisite" in runner.prompts[1]
    assert res.course_id == "dice-probability"


def test_invalid_course_after_repair_fails_clearly_and_writes_nothing(tmp_path, repo):
    bad = json.dumps({"course": {"id": "x", "title": "x", "topics": [
        {"id": "a", "title": "A", "kind": "concept", "prereqs": ["b"]},
        {"id": "b", "title": "B", "kind": "concept", "prereqs": ["a"]}]}})
    with pytest.raises(DiscoveryError, match="not valid.*cycle.*Nothing was written"):
        run_discovery(tmp_path / "vault", repo, Canned(bad, bad), FakeFetcher(), "x")
    assert not (tmp_path / "vault" / "courses").exists()


def test_runner_failure_is_reported(tmp_path, repo):
    with pytest.raises(DiscoveryError, match="runner failed"):
        run_discovery(tmp_path / "vault", repo, Canned(RunnerError("boom")), FakeFetcher(), "x")


def test_syllabus_goes_into_the_prompt(tmp_path, repo):
    runner = Canned(reply())
    run_discovery(tmp_path / "vault", repo, runner, FakeFetcher(), "dice", syllabus="Week 1: dice and coins")
    assert "Week 1: dice and coins" in runner.prompts[0] and "Do not search for another syllabus" in runner.prompts[0]


def test_prompt_states_kind_decides_sequence_and_mark_schemes_first():
    from learnharness.discovery.prompt import build_discovery_prompt

    p = build_discovery_prompt("x")
    assert "`kind` decides how the topic is taught" in p and p.index("published mark schemes") < p.index("problem sets")


def test_excerpt_matching():
    assert excerpt_found("MARK scheme:  M1 for 6/36 or 1/6 oe", "..mark scheme: m1\nfor 6/36 or 1/6 oe")  # case and whitespace
    assert excerpt_found("P(A|B) = P(A and B) / P(B) for all events", "so P(A | B)=P(A and B)/ P(B) for all  events")  # maths spacing
    assert not excerpt_found("short", "short")
    assert not excerpt_found("completely different statement about something else", "unrelated page text " * 20)


def test_text_extraction():
    assert "Hello world" in html_to_text("<p>Hello <b>world</b></p><script>var x=1;</script>")
    assert "var x" not in html_to_text("<script>var x=1;</script><p>a</p>")
    pdf = _make_pdf("Mark scheme here")
    assert "Mark scheme here" in bytes_to_text(pdf, "application/octet-stream", "https://x/y")
    with pytest.raises(FetchError):
        bytes_to_text(b"%PDF-1.4 garbage", "application/pdf", "https://x/y.pdf")


def _make_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    return out + b"trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
