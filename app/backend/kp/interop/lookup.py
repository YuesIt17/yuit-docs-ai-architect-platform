"""Shared lookup validation. Arguments never carry authority."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kp.interop import TOOL_ROLES
from kp.interop.outcomes import (
    FORBIDDEN_ARGUMENT_KEYS,
    MAX_LIMIT,
    MAX_QUERY_CHARS,
    documents_result,
    empty_result,
    project_document,
)
from kp.security.rbac import Principal

_calls = 0


class LookupInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=MAX_QUERY_CHARS)
    limit: int = Field(default=MAX_LIMIT, ge=1, le=MAX_LIMIT)


def note_lookup() -> None:
    global _calls
    _calls += 1


def lookup_count() -> int:
    return _calls


def reset_lookup_count() -> None:
    global _calls
    _calls = 0


def execute_lookup(
    principal: Principal,
    arguments: dict[str, Any],
    search: Callable[[str, Principal, int], tuple[list[Any], int]],
    *,
    protocol: str,
) -> dict[str, Any]:
    """Validate, authorize, then search. A bad argument does not fall through to a wider query."""
    if not isinstance(arguments, dict):
        return empty_result("malformed", reason="malformed", protocol=protocol)
    present = {str(key).casefold() for key in arguments}
    if present & FORBIDDEN_ARGUMENT_KEYS:
        return empty_result("malformed", reason="forbidden_argument", protocol=protocol)
    if principal.role not in TOOL_ROLES:
        return empty_result("denied", reason="role_denied", protocol=protocol)
    try:
        parsed = LookupInput.model_validate(arguments)
    except ValidationError:
        return empty_result("malformed", reason="malformed", protocol=protocol)
    if _has_control_chars(parsed.query):
        return empty_result("malformed", reason="malformed", protocol=protocol)
    note_lookup()
    documents, withheld = search(parsed.query, principal, parsed.limit)
    projected = [project_document(document) for document in documents]
    return documents_result(projected, withheld=withheld, protocol=protocol)


def _has_control_chars(value: str) -> bool:
    return any(ord(char) < 32 and char not in "\t\n\r" for char in value)


def search_engineering(query: str, principal: Principal, limit: int) -> tuple[list[Any], int]:
    from kp.agents.adk.corpus import search_policy

    documents, withheld = search_policy(query, principal)
    return documents[:limit], withheld


def search_supplier_bounded(query: str, principal: Principal, limit: int) -> tuple[list[Any], int]:
    from kp.interop.supplier_corpus import search_supplier

    return search_supplier(query, principal, limit=limit)
