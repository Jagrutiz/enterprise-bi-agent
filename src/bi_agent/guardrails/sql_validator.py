from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

# Statement types that may appear at the top of a query (read-only).
ALLOWED_ROOT_NODES = (exp.Select, exp.Union, exp.Intersect, exp.Except)

# Operations that must never appear anywhere inside a query.
_FORBIDDEN_NAMES = [
    "Insert", "Update", "Delete", "Drop", "Alter", "AlterTable", "Create",
    "Merge", "Command", "TruncateTable", "Into", "Grant", "Copy",
]
FORBIDDEN_NODES = tuple(
    getattr(exp, name) for name in _FORBIDDEN_NAMES if hasattr(exp, name)
)


@dataclass(frozen=True)
class ValidationResult:
    """The guard's verdict: is_safe, and a short reason when blocked."""

    is_safe: bool
    reason: str = ""


def _block(reason: str) -> ValidationResult:
    return ValidationResult(is_safe=False, reason=reason)


def validate_sql(sql: str) -> ValidationResult:
    """Allow a query only if it is exactly one read-only SELECT statement."""
    if not sql or not sql.strip():
        return _block("The query is empty.")

    try:
        statements = [s for s in sqlglot.parse(sql) if s is not None]
    except SqlglotError:
        return _block("The query could not be parsed as valid SQL.")

    if len(statements) == 0:
        return _block("The query is empty.")
    if len(statements) > 1:
        return _block("Only one SQL statement is allowed.")

    statement = statements[0]
    if not isinstance(statement, ALLOWED_ROOT_NODES):
        return _block(
            f"Only SELECT queries are allowed (found {type(statement).__name__})."
        )

    forbidden = statement.find(*FORBIDDEN_NODES)
    if forbidden is not None:
        return _block(
            f"Forbidden operation inside the query: {type(forbidden).__name__}."
        )

    return ValidationResult(is_safe=True)