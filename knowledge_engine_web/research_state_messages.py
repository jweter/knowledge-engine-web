"""Fixed explanation message for a Research Report's `research_state`.

Mirrors `ask.html`'s JS `RESEARCH_STATE_MESSAGES` object: an exact-key
lookup with no case or whitespace normalization, so a future
server-rendered fallback can show the same state explanation without
JavaScript. Unlike `research_state_badges.py`'s case-insensitive matching,
this lookup is intentionally strict -- it mirrors the JS object's plain
property access, where `"RESEARCHED_ANSWER"` is simply a different,
unmapped key from `"researched_answer"`.
"""

from __future__ import annotations

_MESSAGES_BY_RESEARCH_STATE = {
    "indexed_answer": "Indexed evidence was sufficient for the grounded answer shown above.",
    "research_required": (
        "Indexed coverage is thin; bounded research is required before a fuller "
        "grounded answer can be released."
    ),
    "researching": "Bounded research is still in progress.",
    "partial_answer": (
        "This is a grounded partial answer from indexed evidence. Additional "
        "discovered leads did not become the evidence used for this answer."
    ),
    "researched_answer": (
        "Indexed coverage was insufficient, so Research mode broadened the search. "
        "Newly acquired literature passed grounded EvidenceRecord promotion, the "
        "original question was re-run, and the released answer uses that "
        "re-retrieved grounded evidence."
    ),
    "insufficient_evidence": (
        "The bounded research path completed, but it did not produce enough "
        "grounded evidence for a releaseable answer."
    ),
    "provider_degraded": (
        "A grounded answer is available, but one or more attempted research "
        "providers were incomplete or unavailable -- see the coverage detail below."
    ),
    "blocked": (
        "A required retrieval, grounded-completion, or release gate blocked this research run."
    ),
}


def research_state_message(
    research_state: str | None, *, evidence_source: str | None = "local_corpus"
) -> str | None:
    """Return the explanation for `research_state`, or `None` if unmapped.

    Legacy callers omit `evidence_source` for the local-corpus path; callers
    projecting a durable result must pass its actual source (including None
    when absent) so partial results never assert unsupported provenance.

    Matching is an exact key match with no case or whitespace
    normalization. `None`, the empty string, a differently-cased or
    whitespace-padded variant of a known key, and any other unrecognized
    value all fail closed to `None` rather than raising.
    """

    if not isinstance(research_state, str):
        return None
    if research_state == "partial_answer":
        if evidence_source == "online_evidence_only":
            return (
                "This is a partial result from content-checked online evidence, not a "
                "synthesized answer from the local indexed corpus. See the cited sources "
                "and coverage limitations in the Research Report."
            )
        if evidence_source != "local_corpus":
            return (
                "This is a partial research result. The evidence source is unknown; consult "
                "the available provenance and limitations."
            )
    return _MESSAGES_BY_RESEARCH_STATE.get(research_state)


__all__ = ["research_state_message"]
