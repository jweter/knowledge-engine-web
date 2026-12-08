"""Human-readable label for a Research job's `evidence_source` (WEB-FRD, Ask/Mobile
Review provenance disclosure).

`research_jobs.py` writes `evidence_source` as `"local_corpus"` or
`"online_evidence_only"` into a completed job's presentation payload. This
module turns that machine value into a short label a server-rendered
template can show directly, with no JavaScript, and never raises on an
unrecognized or missing value (a session recorded before `evidence_source`
existed, or a future value this module has not been taught yet).
"""

from __future__ import annotations

_LABELS_BY_NORMALIZED_SOURCE = {
    "local_corpus": "Local indexed corpus",
    "online_evidence_only": "Online evidence only (no local corpus)",
}
_UNKNOWN_EVIDENCE_SOURCE_LABEL = "Unknown evidence source"


def evidence_source_label(evidence_source: str | None) -> str:
    """Return the short label for `evidence_source`.

    Matching is case-insensitive and tolerant of surrounding whitespace.
    Anything that is not exactly one of the known values -- including
    `None`, the empty string, and any unrecognized string -- fails closed
    to `"Unknown evidence source"` rather than raising.
    """

    if not isinstance(evidence_source, str):
        return _UNKNOWN_EVIDENCE_SOURCE_LABEL

    normalized = evidence_source.strip().casefold()
    return _LABELS_BY_NORMALIZED_SOURCE.get(normalized, _UNKNOWN_EVIDENCE_SOURCE_LABEL)


__all__ = ["evidence_source_label"]
