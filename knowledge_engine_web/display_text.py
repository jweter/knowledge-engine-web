"""Mirrors ask.html's JS `text()` helper for server-rendered field fallbacks."""

from __future__ import annotations

from typing import Any

_DEFAULT_FALLBACK = "not available"


def display_text(value: Any, fallback: str = _DEFAULT_FALLBACK) -> str:
    """Return `value` converted to text, or `fallback` when it is missing.

    `None` and the empty string map to `fallback`. Every other value,
    including `0`, `False`, and a whitespace-only string, maps to
    `str(value)` unchanged -- no trimming or case normalization.
    """

    if value is None or value == "":
        return fallback
    return str(value)


__all__ = ["display_text"]
