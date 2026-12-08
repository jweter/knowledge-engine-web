from __future__ import annotations

import pytest

from knowledge_engine_web.evidence_source_labels import evidence_source_label


def test_local_corpus_maps_to_local_indexed_corpus() -> None:
    assert evidence_source_label("local_corpus") == "Local indexed corpus"


def test_online_evidence_only_maps_to_online_evidence_only_label() -> None:
    assert evidence_source_label("online_evidence_only") == "Online evidence only (no local corpus)"


def test_matching_is_case_insensitive() -> None:
    assert evidence_source_label("LOCAL_CORPUS") == "Local indexed corpus"
    assert evidence_source_label("Online_Evidence_Only") == "Online evidence only (no local corpus)"


def test_matching_strips_surrounding_whitespace() -> None:
    assert evidence_source_label("  local_corpus\n") == "Local indexed corpus"
    assert evidence_source_label("\t online_evidence_only  ") == (
        "Online evidence only (no local corpus)"
    )


def test_case_and_whitespace_combined() -> None:
    assert evidence_source_label("  ONLINE_EVIDENCE_ONLY  ") == (
        "Online evidence only (no local corpus)"
    )


def test_none_maps_to_unknown_evidence_source() -> None:
    assert evidence_source_label(None) == "Unknown evidence source"


def test_empty_string_maps_to_unknown_evidence_source() -> None:
    assert evidence_source_label("") == "Unknown evidence source"


def test_whitespace_only_string_maps_to_unknown_evidence_source() -> None:
    assert evidence_source_label("   ") == "Unknown evidence source"


def test_unrecognized_string_maps_to_unknown_evidence_source() -> None:
    assert evidence_source_label("some_future_source") == "Unknown evidence source"


@pytest.mark.parametrize("non_string_value", [123, 1.5, True, [], {}, object()])
def test_non_string_values_never_raise_and_map_to_unknown(non_string_value: object) -> None:
    label = evidence_source_label(non_string_value)  # type: ignore[arg-type]
    assert label == "Unknown evidence source"
