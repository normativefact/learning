"""Manual-prototype kit: `learn proto ...`. An entry-point layer, like cli.

The learner runs the tutoring loop by hand (chat windows play the models, Anki
schedules, a sheet records). This package only does the clerical work: fill
prompts, copy them, keep the note, time the activity, shape a sheet row.

It makes no model calls, never picks the topic, activity or fade level, and
never computes mastery. cf. docs/CODEMAP.md; imports model, pedagogy, store, notes.
"""
