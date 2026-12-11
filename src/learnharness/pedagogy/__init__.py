"""Teaching decisions as pure functions. Imports model/ only; no I/O except
reading the packaged brief templates.

- thresholds.py   every tunable number (mastery, pass marks, fading) in one place
- progression.py  how a topic record moves between stages after an activity
- policy.py       which ActivityKind a topic gets next
- sequencing.py   which topic comes next
- fading.py       worked-example fading level after a score
- briefs.py       renders briefs/<kind>.md into the text the content writer follows
"""
