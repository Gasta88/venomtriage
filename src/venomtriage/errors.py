"""venomtriage-specific exception types.

Invariant violations raise :class:`InvariantError` — a distinct type from
``ValueError``/``AssertionError`` so downstream stages can tell invariant
breaches apart from ordinary errors (issue-2 FR-8).
"""


class VenomtriageError(Exception):
    """Base class for all venomtriage-specific errors."""


class InvariantError(VenomtriageError):
    """Raised when a data invariant (composition sum, unknown residue, table
    schema, parse shape) is violated. Distinct from ValueError/AssertionError."""
