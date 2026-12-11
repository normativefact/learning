"""Orchestration: the only layer that combines pedagogy, store, checking,
grading and notes.

- factory.py  build a TutorService for a vault (config, course, state, graders)
- service.py  TutorService: next, register_item, hint, skip, status, dispute
- submit.py   the submit flow: read answer, check, grade, advance, write feedback
- session.py  the phase machine that stops the agent skipping steps
- errors.py   TutorError, PhaseError (messages are read by the session agent)
"""
