from __future__ import annotations

import pytest
from knowledge_engine_ai.copilot.research_state import ResearchState

from knowledge_engine_web.research_state_badges import research_state_badge


@pytest.mark.parametrize(
    ("research_state", "expected"),
    [
        ("indexed_answer", ("Indexed answer", "is-answered")),
        ("research_required", ("Research required", "is-partial")),
        ("researching", ("Researching", "is-partial")),
        ("researched_answer", ("Answered", "is-answered")),
        ("partial_answer", ("Partial answer", "is-partial")),
        ("insufficient_evidence", ("Insufficient evidence", "is-insufficient")),
        ("blocked", ("Blocked", "is-blocked")),
        ("provider_degraded", ("Provider degraded", "is-degraded")),
    ],
)
def test_recognized_research_state_maps_to_its_fixed_badge(
    research_state: str, expected: tuple[str, str]
) -> None:
    assert research_state_badge(research_state) == expected


@pytest.mark.parametrize(
    ("research_state", "expected"),
    [
        ("RESEARCHED_ANSWER", ("Answered", "is-answered")),
        ("  blocked  ", ("Blocked", "is-blocked")),
        ("  Provider_Degraded  ", ("Provider degraded", "is-degraded")),
        ("\tPartial_Answer\n", ("Partial answer", "is-partial")),
    ],
)
def test_matching_is_case_insensitive_and_strips_whitespace(
    research_state: str, expected: tuple[str, str]
) -> None:
    assert research_state_badge(research_state) == expected


def test_none_maps_to_unknown_badge() -> None:
    assert research_state_badge(None) == ("Unknown", "is-unknown")


def test_empty_string_maps_to_unknown_badge() -> None:
    assert research_state_badge("") == ("Unknown", "is-unknown")


def test_whitespace_only_string_maps_to_unknown_badge() -> None:
    assert research_state_badge("   ") == ("Unknown", "is-unknown")


def test_unrecognized_string_maps_to_unknown_badge_without_raising() -> None:
    assert research_state_badge("totally_unknown_state") == ("Unknown", "is-unknown")


@pytest.mark.parametrize("state", list(ResearchState))
def test_all_ai_workflow_states_have_labels(state: ResearchState) -> None:
    assert research_state_badge(state.value) != ("Unknown", "is-unknown")
