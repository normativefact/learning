You are building a course and a bank of real exam-style questions for one learner.

Subject or goal: {subject}

{syllabus_block}

Use web search and page fetching to do this. If your search tool cannot open a page, fetch it with curl in a shell. Work in this order:

1. {syllabus_step}
2. For each topic, look for questions that come with their answers, in this order of preference:
   a. published mark schemes (past exam papers with their mark schemes, AP scoring guidelines, and similar);
   b. problem sets with worked solutions (university course pages, open textbooks).
   Prefer a few good entries to many weak ones. Skip anything you cannot open.

How to set the fields:

- `kind` decides how the topic is taught, so choose it with care:
  - `fact`: a few things to remember (definitions, notation, named results). Taught by a guess, then a statement and recall.
  - `concept`: why and when something holds. Taught by struggling with contrasting cases first, then a consolidation.
  - `procedure`: a method to carry out. Taught by worked examples that fade into full problems.
- `prereqs` lists topic ids that must come first. No cycles. Topic order in the list is the suggested teaching order.
- `question_types`: 2 to 5 kinds of question that this topic is tested with in the sources, each with a short `id` slug and a one-line description.
- `tier` of a bank entry: 1 if `answer_material` is a published mark scheme, 2 if it is a worked solution.

Hard rules about sources. The engine will fetch every URL you give and look for your excerpt in the page text. A source whose URL does not open, or whose excerpt is not found, is thrown away, and a bank entry left with no source is thrown away too.

- Give only URLs you actually opened in this session. Never construct a URL from memory.
- `excerpt` must be copied word for word from the page: 40 to 300 characters, from the part that supports the entry (for a bank entry, the mark scheme or solution itself). Do not paraphrase, summarise or fix typos.
- `source.kind` is one of `mark_scheme`, `solution`, `syllabus`, `reference`.
- In `question` and `answer_material`, write the question and its mark scheme or solution as found, tidied for reading, with maths in LaTeX (`$...$`).

Reply with one JSON object and nothing else:

```json
{{
  "course": {{
    "id": "short-slug",
    "title": "...",
    "topics": [
      {{
        "id": "topic-slug", "title": "...", "kind": "fact|concept|procedure",
        "prereqs": ["other-topic-id"], "summary": "what the topic covers, 1-3 sentences",
        "sources": [{{"url": "...", "title": "...", "kind": "syllabus", "excerpt": "..."}}],
        "question_types": [{{"id": "slug", "description": "..."}}]
      }}
    ]
  }},
  "bank": [
    {{
      "topic_id": "topic-slug", "question": "...", "answer_material": "...", "tier": 1,
      "source": {{"url": "...", "title": "...", "kind": "mark_scheme", "excerpt": "..."}}
    }}
  ]
}}
```
