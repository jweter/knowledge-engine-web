from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_TEMPLATE = ROOT / "knowledge_engine_web" / "templates" / "base.html"
LAYER1_SCRIPT = ROOT / "knowledge_engine_web" / "static" / "research_report_layer1.js"


def test_base_template_loads_research_report_layer1_renderer() -> None:
    base = BASE_TEMPLATE.read_text(encoding="utf-8")

    assert '<script src="/static/research_report_layer1.js" defer></script>' in base


def test_layer1_renderer_consumes_structured_report_fields_without_html_injection() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    for field in (
        "research_report",
        "bottom_line",
        "conclusion_rows",
        "certainty",
        "certainty_rationale",
        "missing_direct_evidence",
    ):
        assert field in script

    assert "innerHTML" not in script
    assert ".narrative" not in script
    assert "textContent" in script


def test_layer2_renderer_exposes_structured_evidence_and_methodology() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    for field in (
        "supporting_evidence_ids",
        "contradicting_or_null_evidence_ids",
        "directness",
        "direct_evidence_summary",
        "indirect_evidence_summary",
        "indexed_before_run_evidence_ids",
        "acquired_during_run_evidence_ids",
        "provider_coverage_completeness",
        "degraded_providers",
        "provider_statuses",
        "missing_evidence",
        "limitations",
        "session_id",
        "research_state",
    ):
        assert field in script

    for label in (
        "Evidence and methodology",
        "Supporting evidence IDs",
        "Null / contradictory evidence IDs",
        "Evidence provenance",
        "Provider coverage and degradation",
        "Limitations and missing evidence",
        "Research session identity",
    ):
        assert label in script

    assert 'details.id = "research-report-layer2"' in script
    assert "renderLayer2(block, report, evidenceLinksResolvable)" in script
    assert "innerHTML" not in script


def test_layer2_evidence_ids_link_to_authoritative_claim_detail() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    assert "appendEvidenceLinks" in script
    assert "`/claims/${encodeURIComponent(String(value))}`" in script
    assert "Open evidence detail for" in script
    assert "supporting_evidence_ids" in script
    assert "contradicting_or_null_evidence_ids" in script
    assert "indexed_before_run_evidence_ids" in script
    assert "acquired_during_run_evidence_ids" in script
    assert "innerHTML" not in script


def test_layer2_online_evidence_ids_are_not_linked_to_claim_detail() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    assert 'evidenceSource !== "online_evidence_only"' in script
    assert "evidenceLinksResolvable" in script
    assert "online-evidence excerpt IDs, not local EvidenceRecord IDs" in script
    assert "payload.result.evidence_source" in script


def test_layer2_provider_rows_use_only_contract_fields() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    for field in ("provider", "attempted", "outcome", "reason"):
        assert f"status.{field}" in script

    assert "JSON.stringify(status" not in script


def test_layer1_renderer_preserves_verified_base_result_when_report_is_unavailable() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    assert "The verified base answer remains available" in script
    assert "researchReport.available" in script
    assert "researchReport.report" in script


def test_completed_report_hides_stale_pipeline_metadata_before_answer() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    assert "hideCompletedPipelineMetadata(resultNode)" in script
    assert "previousElementSibling" in script
    assert "sibling.hidden = true" in script


def test_layer1_hydration_retries_transient_or_stale_fetches() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    assert "MAX_HYDRATE_ATTEMPTS" in script
    assert "shouldRetry = true" in script
    assert "window.setTimeout" in script
    assert "attempt + 1" in script


def test_layer1_shows_key_limitations_and_directness_without_opening_layer2() -> None:
    script = LAYER1_SCRIPT.read_text(encoding="utf-8")

    assert "renderKeyLimitations(block, report)" in script
    assert script.index("renderKeyLimitations(block, report)") < script.index(
        "renderLayer2(block, report, evidenceLinksResolvable);\n    resultNode"
    )
    assert "Key limitations and missing evidence" in script
    assert "report.missing_evidence" in script
    assert "report.degraded_providers" in script
    assert "research-report-degradation-notice" in script
    assert "directnessBadge(evidenceLine, row.directness)" in script
    assert "directnessBadge(section, row.directness)" in script
    assert "null or contradicting" in script
    assert "innerHTML" not in script
