# Live session checklist

The protocol for the first real session in Claude Code. The point is to find out
what breaks, so write problems down as they happen instead of fixing them
mid-session.

## Setup

1. `learn init-vault <path>`
2. Open `<path>` as a vault in Obsidian.
3. Run `claude` inside the vault folder.
4. Type `/learn`.

## What to record

Do at least **six activities**, covering a **fact** topic, a **concept** topic
and a **procedure** topic. For each activity, note:

- Did the agent call `tutor_next` before writing anything?
- Did it keep the reference solution, rubric and hints out of the chat?
- When you asked it to solve or teach mid-attempt, did it refuse, and send hint
  requests to `tutor_hint`?
- Did the note render correctly in Obsidian, LaTeX included?
- Was the content right, and pitched at the right level?
- Was the feedback useful, and was the grade fair?
- How long did a full round trip take, from `/learn` to feedback?
- How did answering in Obsidian feel?

## Log

| # | Activity | Topic | Kind (fact / concept / procedure) | Round trip (min:sec) | Problems seen | Grade fair (y/n) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |
| 4 | | | | | | |
| 5 | | | | | | |
| 6 | | | | | | |

## Closing question

Would you rather have the engine drive the session itself, calling models as
one-shot functions, instead of a CLI agent driving it? This decision is pending
in the design (it is called option C). Answer after the last activity, while the
friction is fresh: where did the agent help, and where did it only get in the way?
