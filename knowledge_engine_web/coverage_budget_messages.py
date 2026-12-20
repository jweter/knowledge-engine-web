"""Acquisition-budget status message for a Research Report's coverage panel.

Mirrors `ask.html`'s JS coverage-budget branch so a server-rendered,
no-JavaScript fallback can show the same sentence. The branch order is the
JS order: a truthy `skipped_budget_count` wins, then a truthy
`acquisition_plan_skipped_reason`, then a truthy `acquisition_plan_error`,
and otherwise the panel states explicitly that nothing was reported rather
than showing a blank field.

Truthiness follows JavaScript for the inputs a JSON payload can carry:
`None`, `0`, `0.0`, `NaN`, `False` and the empty string are all "not
reported". The function is pure and never raises.
"""

from __future__ import annotations

import math
from typing import Any

_NOTHING_REPORTED = "no acquisition budget exhaustion reported"


def _reported(value: Any) -> bool:
    """JavaScript truthiness for JSON-shaped values (NaN is falsy, as in JS)."""
    if isinstance(value, float) and math.isnan(value):
        return False
    return isinstance(value, (list, dict)) or bool(value)


def _text(value: Any) -> str:
    """Render a value the way a JS template literal would for JSON scalars."""
    if isinstance(value, dict):
        return "[object Object]"
    if isinstance(value, list):
        return ",".join("" if item is None else _text(item) for item in value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def coverage_budget_message(
    skipped_budget_count: Any,
    acquisition_plan_skipped_reason: Any,
    acquisition_plan_error: Any,
) -> str:
    """Return the acquisition-budget status sentence for the coverage panel."""

    if _reported(skipped_budget_count):
        return (
            f"{_text(skipped_budget_count)} candidate(s) skipped because the "
            "acquisition budget was exhausted."
        )
    if _reported(acquisition_plan_skipped_reason):
        return f"acquisition plan not attempted -- {_text(acquisition_plan_skipped_reason)}"
    if _reported(acquisition_plan_error):
        return f"acquisition plan failed -- {_text(acquisition_plan_error)}"
    return _NOTHING_REPORTED


__all__ = ["coverage_budget_message"]
