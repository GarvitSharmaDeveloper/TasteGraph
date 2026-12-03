"""Errors whose message is safe to show to the user as-is."""


class TasteGraphError(Exception):
    """Base class: the message explains what went wrong in plain words."""


class ValidationError(TasteGraphError):
    """The input is missing or malformed (empty name, bad email, weak password...)."""


class NotFoundError(TasteGraphError):
    """A username or business that the request refers to does not exist."""


class ConflictError(TasteGraphError):
    """The request clashes with existing data (username taken, already following...)."""
