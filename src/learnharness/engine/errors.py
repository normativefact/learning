"""Errors raised to the session agent. Messages are instructions it can act on."""


class TutorError(Exception):
    pass


class PhaseError(TutorError):
    """A tool was called at the wrong point in the loop. cf. session.py."""
