from __future__ import annotations

import json
from pathlib import Path

import pytest
from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader, select_autoescape

from knowledge_engine_web.evidence_reader import (
    EvidenceRecordsError,
    count_evidence_records,
    index_evidence_records_by_doi,
    index_evidence_records_by_id,
    list_evidence_records_for_doi,
    read_evidence_record,
)


def _write_jsonl(path: Path, *records: dict[str, object]) -> None:
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")


def test_read_evidence_record_returns_none_when_the_file_does_not_exist(tmp_path: Path) -> None:
    assert read_evidence_record(tmp_path / "missing.jsonl", "ev-1") is None


def test_read_evidence_record_returns_none_for_an_unmatched_id(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(path, {"evidence_record_id": "ev-1", "claim_text": "Some claim."})

    assert read_evidence_record(path, "ev-does-not-exist") is None


def test_read_evidence_record_returns_the_matching_records_fields(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {"evidence_record_id": "ev-other", "claim_text": "Not this one."},
        {
            "evidence_record_id": "ev-1",
            "research_question": "Does X reduce Y?",
            "claim_text": "X reduces Y.",
            "evidence_direction": "supports",
            "study_type": "randomized_controlled_trial",
            "source_type": "paper",
            "source_title": "A Trial of X",
            "source_doi": "10.1000/example",
            "population": "Adults with Y.",
            "intervention": "X, once weekly.",
            "comparator": "Placebo.",
            "outcome": "Change in Y.",
            "result_summary": "X reduced Y by 10% versus placebo.",
            "short_source_excerpt": "Y was reduced by 10%.",
            "limitations": ["Single trial.", "Short follow-up."],
            "uncertainty_notes": "Needs replication.",
            "confidence_note": "High confidence the extraction is accurate.",
            "extraction_method": "manual_human_review",
            "extraction_status": "draft_manual_prototype",
            "review_status": "draft",
        },
    )

    detail = read_evidence_record(path, "ev-1")

    assert detail is not None
    assert detail.evidence_record_id == "ev-1"
    assert detail.research_question == "Does X reduce Y?"
    assert detail.claim_text == "X reduces Y."
    assert detail.evidence_direction == "supports"
    assert detail.result_summary == "X reduced Y by 10% versus placebo."
    assert detail.limitations == ["Single trial.", "Short follow-up."]
    assert detail.confidence_note == "High confidence the extraction is accurate."


def test_read_evidence_record_defaults_missing_optional_fields(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(path, {"evidence_record_id": "ev-1"})

    detail = read_evidence_record(path, "ev-1")

    assert detail is not None
    assert detail.claim_text is None
    assert detail.limitations == []


def test_read_evidence_record_skips_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    path.write_text(
        '\n{"evidence_record_id": "ev-1", "claim_text": "X."}\n\n',
        encoding="utf-8",
    )

    detail = read_evidence_record(path, "ev-1")

    assert detail is not None
    assert detail.claim_text == "X."


def test_read_evidence_record_raises_on_a_malformed_json_line(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    path.write_text("not json\n", encoding="utf-8")

    with pytest.raises(EvidenceRecordsError):
        read_evidence_record(path, "ev-1")


def test_read_evidence_record_captures_review_checklist(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {
            "evidence_record_id": "ev-1",
            "review_checklist": {"source_verified": True, "doi_verified": True},
        },
    )

    detail = read_evidence_record(path, "ev-1")

    assert detail is not None
    assert detail.review_checklist == {"source_verified": True, "doi_verified": True}


def test_read_evidence_record_defaults_missing_review_checklist(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(path, {"evidence_record_id": "ev-1"})

    detail = read_evidence_record(path, "ev-1")

    assert detail is not None
    assert detail.review_checklist == {}


def test_count_evidence_records_returns_zero_when_the_file_does_not_exist(tmp_path: Path) -> None:
    assert count_evidence_records(tmp_path / "missing.jsonl") == 0


def test_count_evidence_records_counts_non_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {"evidence_record_id": "ev-1"},
        {"evidence_record_id": "ev-2"},
        {"evidence_record_id": "ev-3"},
    )

    assert count_evidence_records(path) == 3


def test_list_evidence_records_for_doi_returns_an_empty_list_when_the_file_does_not_exist(
    tmp_path: Path,
) -> None:
    assert list_evidence_records_for_doi(tmp_path / "missing.jsonl", "10.1000/example") == []


def test_list_evidence_records_for_doi_returns_an_empty_list_for_an_unmatched_doi(
    tmp_path: Path,
) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(path, {"evidence_record_id": "ev-1", "source_doi": "10.1000/other"})

    assert list_evidence_records_for_doi(path, "10.1000/example") == []


def test_list_evidence_records_for_doi_returns_every_matching_record(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {"evidence_record_id": "ev-1", "source_doi": "10.1000/example", "claim_text": "First."},
        {"evidence_record_id": "ev-2", "source_doi": "10.1000/other", "claim_text": "Unrelated."},
        {"evidence_record_id": "ev-3", "source_doi": "10.1000/example", "claim_text": "Second."},
    )

    records = list_evidence_records_for_doi(path, "10.1000/example")

    assert [record.evidence_record_id for record in records] == ["ev-1", "ev-3"]


@pytest.mark.parametrize("query", ["10.1000/example", "DOI: 10.1000/EXAMPLE"])
def test_list_evidence_records_for_doi_normalizes_the_doi_before_comparing(
    tmp_path: Path,
    query: str,
) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {"evidence_record_id": "ev-1", "source_doi": "https://doi.org/10.1000/EXAMPLE"},
    )

    records = list_evidence_records_for_doi(path, query)

    assert [record.evidence_record_id for record in records] == ["ev-1"]


def test_list_evidence_records_for_doi_raises_on_a_malformed_json_line(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    path.write_text("not json\n", encoding="utf-8")

    with pytest.raises(EvidenceRecordsError):
        list_evidence_records_for_doi(path, "10.1000/example")


def test_index_evidence_records_by_doi_normalizes_and_groups_records(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "evidence_record_id": "ev-1",
                        "source_doi": "https://doi.org/10.1000/EXAMPLE",
                    }
                ),
                json.dumps({"evidence_record_id": "ev-2", "source_doi": "doi:10.1000/example"}),
                json.dumps({"evidence_record_id": "ev-no-doi", "source_doi": None}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    records = index_evidence_records_by_doi(path)

    assert list(records) == ["10.1000/example"]
    assert [record.evidence_record_id for record in records["10.1000/example"]] == [
        "ev-1",
        "ev-2",
    ]


def test_index_evidence_records_by_id_returns_an_empty_dict_when_the_file_does_not_exist(
    tmp_path: Path,
) -> None:
    assert index_evidence_records_by_id(tmp_path / "missing.jsonl") == {}


def test_index_evidence_records_by_id_keys_records_by_their_id(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {"evidence_record_id": "ev-1", "claim_text": "First claim."},
        {"evidence_record_id": "ev-2", "claim_text": "Second claim."},
    )

    records = index_evidence_records_by_id(path)

    assert set(records) == {"ev-1", "ev-2"}
    assert records["ev-1"].claim_text == "First claim."
    assert records["ev-2"].claim_text == "Second claim."


def test_index_evidence_records_by_id_matches_read_evidence_record_for_each_id(
    tmp_path: Path,
) -> None:
    """The bulk index and the single-record reader must agree -- same data, same parsing."""

    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {"evidence_record_id": "ev-1", "claim_text": "First claim.", "study_type": "rct"},
        {"evidence_record_id": "ev-2", "claim_text": "Second claim.", "study_type": "cohort"},
    )

    records = index_evidence_records_by_id(path)

    for evidence_record_id in ("ev-1", "ev-2"):
        assert records[evidence_record_id] == read_evidence_record(path, evidence_record_id)


def test_index_evidence_records_by_id_skips_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    path.write_text(
        '\n{"evidence_record_id": "ev-1"}\n\n{"evidence_record_id": "ev-2"}\n\n',
        encoding="utf-8",
    )

    assert set(index_evidence_records_by_id(path)) == {"ev-1", "ev-2"}


def test_index_evidence_records_by_id_raises_on_a_malformed_json_line(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    path.write_text("not json\n", encoding="utf-8")

    with pytest.raises(EvidenceRecordsError):
        index_evidence_records_by_id(path)


@pytest.mark.parametrize("bad", ["10.1000/a\x00b", "10.1000/a\x7fb", "10.1000/a\x85b"])
def test_corrupt_doi_cannot_join_evidence(tmp_path: Path, bad: str) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(path, {"evidence_record_id": "ev-1", "source_doi": bad})
    assert not list_evidence_records_for_doi(path, bad)


@pytest.mark.parametrize("sep", ["\u2028", "\u2029", "\x0b", "\x0c", "\x85"])
def test_multiline_doi_does_not_pollute_valid_group(tmp_path: Path, sep: str) -> None:
    path = tmp_path / "evidence_records.jsonl"
    key = "10.1000/ab"
    _write_jsonl(
        path,
        {"evidence_record_id": "bad", "source_doi": key + sep},
        {"evidence_record_id": "good", "source_doi": key},
    )
    assert len(index_evidence_records_by_doi(path)[key]) == 1
    assert not list_evidence_records_for_doi(path, key + sep)
    assert not list_evidence_records_for_doi(path, key + sep + "x")


@pytest.mark.parametrize(
    "stored,expected",
    [
        ("Source-reported statement.", "Source-reported statement."),
        (None, None),
        ("   ", None),
        (42, None),
        ({"value": "unknown shape"}, None),
    ],
)
def test_read_study_attributes_preserves_only_recorded_strings(
    tmp_path: Path, stored: object, expected: str | None
) -> None:
    path = tmp_path / "evidence_records.jsonl"
    fields = ("dose", "duration", "measurement_method", "effect_size", "confidence_interval")
    _write_jsonl(path, {"evidence_record_id": "ev-1", **dict.fromkeys(fields, stored)})
    detail = read_evidence_record(path, "ev-1")
    assert detail is not None
    for field in fields:
        assert getattr(detail, field) == expected


def test_read_study_attributes_missing_from_legacy_record(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(path, {"evidence_record_id": "ev-1"})
    detail = read_evidence_record(path, "ev-1")
    assert detail is not None
    assert detail.dose is None
    assert detail.duration is None
    assert detail.measurement_method is None
    assert detail.effect_size is None
    assert detail.confidence_interval is None


def test_claim_template_renders_study_attributes_without_inventing_values(tmp_path: Path) -> None:
    path = tmp_path / "evidence_records.jsonl"
    _write_jsonl(
        path,
        {
            "evidence_record_id": "ev-1",
            "dose": "<img src=x onerror=alert(1)>",
            "duration": "The trial lasted 12 weeks.",
            "measurement_method": "Measured using an automated device.",
            "effect_size": "A difference of 5 units was reported.",
            "confidence_interval": None,
        },
    )
    detail = read_evidence_record(path, "ev-1")
    environment = Environment(
        loader=ChoiceLoader(
            [
                DictLoader({"base.html": "{% block content %}{% endblock %}"}),
                FileSystemLoader(
                    Path(__file__).resolve().parents[1] / "knowledge_engine_web" / "templates"
                ),
            ]
        ),
        autoescape=select_autoescape(("html",)),
    )
    html = environment.get_template("claim_detail.html").render(
        claim={"evidence_record_id": "ev-1"}, evidence=detail, intelligence=None
    )
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
    assert "<img src=x onerror=alert(1)>" not in html
    assert "The trial lasted 12 weeks." in html
    assert "Measured using an automated device." in html
    assert "A difference of 5 units was reported." in html
    assert "<th>Confidence interval</th><td>Not recorded</td>" in html
