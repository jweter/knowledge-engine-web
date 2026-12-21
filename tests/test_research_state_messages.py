from __future__ import annotations

import pytest

from knowledge_engine_web.research_state_messages import research_state_message


@pytest.mark.parametrize(
    ("research_state", "expected"),
    [
        (
            "indexed_answer",
            "Indexed evidence was sufficient for the grounded answer shown above.",
        ),
        (
            "research_required",
            "Indexed coverage is thin; bounded research is required before a fuller "
            "grounded answer can be released.",
        ),
        ("researching", "Bounded research is still in progress."),
        (
            "partial_answer",
            "This is a grounded partial answer from indexed evidence. Additional "
            "discovered leads did not become the evidence used for this answer.",
        ),
        (
            "researched_answer",
            "Indexed coverage was insufficient, so Research mode broadened the search. "
            "Newly acquired literature passed grounded EvidenceRecord promotion, the "
            "original question was re-run, and the released answer uses that "
            "re-retrieved grounded evidence.",
        ),
        (
            "insufficient_evidence",
            "The bounded research path completed, but it did not produce enough "
            "grounded evidence for a releaseable answer.",
        ),
        (
            "provider_degraded",
            "A grounded answer is available, but one or more attempted research "
            "providers were incomplete or unavailable -- see the coverage detail below.",
        ),
        (
            "blocked",
            "A required retrieval, grounded-completion, or release gate blocked this research run.",
        ),
    ],
)
def test_recognized_research_state_maps_to_its_fixed_message(
    research_state: str, expected: str
) -> None:
    assert research_state_message(research_state) == expected


def test_none_maps_to_none() -> None:
    assert research_state_message(None) is None


def test_empty_string_maps_to_none() -> None:
    assert research_state_message("") is None


def test_whitespace_only_string_maps_to_none() -> None:
    assert research_state_message("   ") is None


@pytest.mark.parametrize(
    "research_state",
    [
        "RESEARCHED_ANSWER",
        "Blocked",
        "  blocked  ",
        "  blocked",
        "blocked  ",
    ],
)
def test_differently_cased_or_padded_known_key_maps_to_none(research_state: str) -> None:
    assert research_state_message(research_state) is None


def test_unrecognized_string_maps_to_none_without_raising() -> None:
    assert research_state_message("totally_unknown_state") is None


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "online_evidence_only",
            "This is a partial result from content-checked online evidence, not a synthesized "
            "answer from the local indexed corpus. See the cited sources and coverage "
            "limitations in the Research Report.",
        ),
        (
            "local_corpus",
            "This is a grounded partial answer from indexed evidence. Additional discovered "
            "leads did not become the evidence used for this answer.",
        ),
        (
            None,
            "This is a partial research result. The evidence source is unknown; consult the "
            "available provenance and limitations.",
        ),
        (
            "future_source",
            "This is a partial research result. The evidence source is unknown; consult the "
            "available provenance and limitations.",
        ),
    ],
)
def test_partial_message_respects_source(source: str | None, expected: str) -> None:
    assert research_state_message("partial_answer", evidence_source=source) == expected
