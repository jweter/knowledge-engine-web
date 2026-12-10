"""Server-rendered certainty badge for a Research Report's `research_state`.

WEB-GQR-1's `research_state` (see `research_jobs.py`/`ai_orchestration.py`)
already drives `/ask`'s Jinja `{% if %}` chain for disclaimer text (see
`templates/ask.html`). Layer 1/Layer 2 Research Report rendering needs the
same value reduced to one short (label, css_class) badge pair without
JavaScript, so this module is a single, deterministic lookup -- the same
"recognized set maps to a fixed display value, anything else fails closed to
Unknown rather than raising" shape `evidence_source_labels.py` already uses
for `evidence_source`.
"""

from __future__ import annotations

#: The one fixed mapping from a lowercased, trimmed `research_state` to its
#: badge (label, css_class). Keys are lowercase because callers are matched
#: case-insensitively; an unrecognized state (including a future AI revision's
#: new value) renders as `_UNKNOWN_BADGE` rather than raising.
_RESEARCH_STATE_BADGES: dict[str, tuple[str, str]] = {
    "indexed_answer": ("Indexed answer", "is-answered"),
    "research_required": ("Research required", "is-partial"),
    "researching": ("Researching", "is-partial"),
    "researched_answer": ("Answered", "is-answered"),
    "partial_answer": ("Partial answer", "is-partial"),
    "insufficient_evidence": ("Insufficient evidence", "is-insufficient"),
    "blocked": ("Blocked", "is-blocked"),
    "provider_degraded": ("Provider degraded", "is-degraded"),
}

_UNKNOWN_BADGE: tuple[str, str] = ("Unknown", "is-unknown")


def research_state_badge(research_state: str | None) -> tuple[str, str]:
    """Return the (label, css_class) badge for one Research Report `research_state`.

    Matching is case-insensitive and tolerates incidental surrounding
    whitespace. `None`, the empty string, and any other unrecognized value
    all fail closed to `("Unknown", "is-unknown")` rather than raising.
    """

    if not isinstance(research_state, str):
        return _UNKNOWN_BADGE
    normalized = research_state.strip().lower()
    return _RESEARCH_STATE_BADGES.get(normalized, _UNKNOWN_BADGE)


__all__ = ["research_state_badge"]
