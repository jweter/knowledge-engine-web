from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from knowledge_engine_web import main, research_jobs
from knowledge_engine_web.ai_orchestration import AICapability
from knowledge_engine_web.main import app
from knowledge_engine_web.online_evidence_orchestration import OnlineEvidenceCapability


def _enable_async_research(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    session_db = tmp_path / "research_sessions.sqlite3"
    monkeypatch.setenv("KE_WEB_DATABASE_URL", f"sqlite:///{tmp_path / 'knowledge.sqlite3'}")
    monkeypatch.setenv("KE_WEB_SESSION_DB_PATH", str(session_db))
    monkeypatch.setenv("KE_WEB_ASYNC_RESEARCH_ENABLED", "true")
    monkeypatch.setattr(
        main,
        "evaluate_ai_capability",
        lambda _settings: AICapability(available=True, session_storage_mode="local"),
    )
    monkeypatch.setattr(main, "answer_retrieval", lambda *_args, **_kwargs: [])
    return session_db


def test_async_ask_submits_a_job_when_only_online_evidence_is_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression for a real gap the online-evidence-only `/ask` fallback left
    unreachable: `synthesis_available` previously came only from the local-corpus/
    Ollama `evaluate_ai_capability`, so a deployment with online evidence enabled but
    no local corpus still showed "Broader Research is unavailable" and never
    submitted a job -- `research_jobs._try_online_fallback` was unreachable dead code
    from every real request. This proves a job is now actually submitted in that
    case; `_execute_research_job`'s own fallback logic is covered separately."""

    session_db = _enable_async_research(tmp_path, monkeypatch)
    monkeypatch.setattr(
        main,
        "evaluate_ai_capability",
        lambda _settings: AICapability(available=False, reason_code="model_not_configured"),
    )
    monkeypatch.setattr(
        main,
        "evaluate_online_evidence_capability",
        lambda _settings: OnlineEvidenceCapability(available=True),
    )

    submitted: list[dict[str, str]] = []

    def fake_submit(settings: object, **kwargs: str) -> research_jobs.ResearchJobView:
        submitted.append(kwargs)
        return research_jobs.create_research_job(
            str(session_db),
            session_id=kwargs["session_id"],
            research_question_id=kwargs["research_question_id"],
            question=kwargs["question"],
        )

    monkeypatch.setattr(main, "submit_research_job", fake_submit)

    response = TestClient(app).get(
        "/ask",
        params={"q": "Does Monster Energy raise blood pressure?", "synthesize": "1"},
    )

    assert response.status_code == 200
    assert len(submitted) == 1
    assert 'id="async-research-session" data-session-id="' in response.text
    assert "Broader Research is unavailable" not in response.text


def test_async_ask_shows_unavailable_notice_when_neither_path_is_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The prior, unchanged behavior: with no local AI and no online evidence
    capability, Ask must still fail honestly to retrieval-only rather than
    submitting a job that can never complete."""

    _enable_async_research(tmp_path, monkeypatch)
    monkeypatch.setattr(
        main,
        "evaluate_ai_capability",
        lambda _settings: AICapability(available=False, reason_code="model_not_configured"),
    )
    monkeypatch.setattr(
        main,
        "evaluate_online_evidence_capability",
        lambda _settings: OnlineEvidenceCapability(available=False, reason_code="feature_disabled"),
    )

    def fail_submit(*_args: object, **_kwargs: object) -> None:
        pytest.fail("submit_research_job must not be called when no Research path is available")

    monkeypatch.setattr(main, "submit_research_job", fail_submit)

    response = TestClient(app).get(
        "/ask",
        params={"q": "Does Monster Energy raise blood pressure?", "synthesize": "1"},
    )

    assert response.status_code == 200
    assert "Broader Research is unavailable on this deployment" in response.text


def test_async_ask_returns_immediately_with_pollable_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)

    def fake_submit(settings: object, **kwargs: str) -> research_jobs.ResearchJobView:
        return research_jobs.create_research_job(
            str(session_db),
            session_id=kwargs["session_id"],
            research_question_id=kwargs["research_question_id"],
            question=kwargs["question"],
        )

    monkeypatch.setattr(main, "submit_research_job", fake_submit)

    response = TestClient(app).get(
        "/ask",
        params={"q": "Does Monster Energy raise blood pressure?", "synthesize": "1"},
    )

    assert response.status_code == 200
    assert 'id="async-research-session" data-session-id="' in response.text
    match = re.search(r'data-session-id="([^"]+)"', response.text)
    assert match is not None
    session_id = match.group(1)

    status = TestClient(app).get(f"/ask/session/{session_id}")
    assert status.status_code == 200
    payload = status.json()
    assert payload["session_id"] == session_id
    assert payload["job_status"] == "queued"
    assert payload["terminal"] is False
    assert payload["result"] is None


def test_async_status_returns_durable_final_presentation_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-complete"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="monster-question",
        question="Does Monster Energy raise blood pressure?",
    )
    research_jobs._mark_completed(
        str(session_db),
        session_id,
        {
            "research_state": "researched_answer",
            "research_state_badge_label": "Answered",
            "research_state_badge_css_class": "is-answered",
            "evidence_source": "local_corpus",
            "evidence_source_label": "Local indexed corpus",
            "narrative_releaseable": True,
            "narrative": "Grounded answer",
            "progress": {
                "progress_stage": "final_answer",
                "final": True,
                "elapsed_ms": 1234,
                "indexed_evidence_record_ids": [],
                "newly_acquired_evidence_record_ids": ["ev-new"],
                "provider_degraded": False,
                "provider_statuses": [],
                "citations": [],
                "limitations": [],
            },
            "conversion_funnel": {
                "time_to_first_grounded_information_ms": 900,
                "time_to_final_report_ms": 1234,
            },
        },
    )

    response = TestClient(app).get(f"/ask/session/{session_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["terminal"] is True
    assert payload["job_status"] == "completed"
    assert payload["result"]["narrative"] == "Grounded answer"
    assert payload["result"]["progress"]["newly_acquired_evidence_record_ids"] == ["ev-new"]
    assert payload["result"]["research_state_badge_label"] == "Answered"
    assert payload["result"]["research_state_badge_css_class"] == "is-answered"
    assert payload["result"]["evidence_source_label"] == "Local indexed corpus"


def test_async_status_reports_a_failed_job_so_the_page_stops_polling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WEB-GQR-5 failure drill: once the background worker has closed a job as
    `failed` (provider rejection, orchestration error, or an unexpected
    crash -- see `tests/test_research_jobs.py`), the poll route the Ask page
    relies on must say so plainly (`terminal`, `job_status == "failed"`, a
    visitor-safe `visitor_error`, no `result`) instead of leaving the visitor
    polling a session that will never complete."""

    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-failed-research"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="failed-question",
        question="Does creatine improve maximal strength?",
    )
    research_jobs._mark_failed(
        str(session_db),
        session_id,
        "Research Copilot has received too many requests recently. Please wait and try again.",
    )

    response = TestClient(app).get(f"/ask/session/{session_id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["terminal"] is True
    assert payload["job_status"] == "failed"
    assert payload["result"] is None
    assert payload["visitor_error"] == (
        "Research Copilot has received too many requests recently. Please wait and try again."
    )


def test_async_status_carries_the_coverage_panel_for_a_degraded_completed_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WEB-GQR-5 failure drills, route level: the durable payload
    `_presentation_payload` now persists (see `tests/test_research_jobs.py`)
    must actually reach `/ask/session/{id}`'s JSON response, not just exist
    inside the sqlite row. Covers three of the eight named failure modes at
    once -- provider rate limit, all providers unavailable is a sibling case
    already covered in `test_research_jobs.py`, and overall budget
    exhausted -- the way a real completed job would actually persist them."""

    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-degraded"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="degraded-question",
        question="Does creatine improve maximal strength?",
    )
    research_jobs._mark_completed(
        str(session_db),
        session_id,
        {
            "research_state": "provider_degraded",
            "research_state_reason": "releaseable_partial_answer_with_degraded_provider_coverage",
            "narrative_releaseable": True,
            "narrative": "Grounded partial answer",
            "progress": None,
            "conversion_funnel": {
                "acquisition_plan": {"skipped_budget_count": 5},
                "time_to_first_grounded_information_ms": 500,
                "time_to_final_report_ms": None,
            },
            "coverage_panel": {
                "federated_discovery_error": None,
                "provider_rows": [
                    {
                        "provider": "semantic_scholar",
                        "label": "rate limited",
                        "css_class": "is-degraded",
                        "reason": "HTTP 429 from Semantic Scholar",
                        "result_count": 0,
                    }
                ],
                "acquisition_routes": [],
                "extraction_error": None,
                "reretrieval_error": None,
                "grounding_failure_count": 0,
            },
        },
    )

    response = TestClient(app).get(f"/ask/session/{session_id}")

    assert response.status_code == 200
    payload = response.json()["result"]
    assert payload["research_state"] == "provider_degraded"
    assert payload["coverage_panel"]["provider_rows"][0]["label"] == "rate limited"
    assert payload["coverage_panel"]["provider_rows"][0]["reason"] == (
        "HTTP 429 from Semantic Scholar"
    )
    assert payload["conversion_funnel"]["acquisition_plan"]["skipped_budget_count"] == 5


def test_refreshing_known_async_session_does_not_start_a_second_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-refresh"
    question = "Does Monster Energy raise blood pressure?"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="monster-question",
        question=question,
    )

    def fail_submit(*_args: object, **_kwargs: object) -> research_jobs.ResearchJobView:
        raise AssertionError("refresh must not submit a second research job")

    monkeypatch.setattr(main, "submit_research_job", fail_submit)

    response = TestClient(app).get(
        "/ask",
        params={"q": question, "synthesize": "1", "session_id": session_id},
    )

    assert response.status_code == 200
    assert session_id in response.text
    assert f'id="async-research-session" data-session-id="{session_id}"' in response.text


def _complete_job_with_evidence(session_db: Path, session_id: str, question: str) -> None:
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="monster-question",
        question=question,
    )
    research_jobs._mark_completed(
        str(session_db),
        session_id,
        {
            "research_state": "researched_answer",
            "narrative_releaseable": True,
            "narrative": "Grounded answer",
            "research_report": {
                "available": True,
                "error_code": None,
                "report": {
                    "indexed_before_run_evidence_ids": ["ev-1"],
                    "acquired_during_run_evidence_ids": ["ev-2"],
                },
            },
        },
    )


def test_mobile_review_status_reports_automated_evidence_before_any_human_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    monkeypatch.setenv("RENDER_GIT_COMMIT", "deployed-sha")
    session_id = "session-mobile-1"
    _complete_job_with_evidence(session_db, session_id, "Does Monster Energy raise blood pressure?")

    response = TestClient(app).get(f"/ask/session/{session_id}/mobile-review")

    assert response.status_code == 200
    payload = response.json()
    assert payload["web_commit"] == "deployed-sha"
    assert payload["response_state"] == "ANSWERED"
    assert payload["evidence_count"] == 2
    assert payload["provenance_traceable"] is True
    assert payload["automated_evidence_state"] == "EVIDENCE_PRESENT"
    assert payload["review"] == "UNREVIEWED"
    assert payload["review_authoritative"] is False
    assert payload["review_build_commit"] == ""
    assert payload["review_history_count"] == 0
    assert payload["remaining_acceptance_debt"] == ["human_mobile_safari_review"]
    assert "notes" not in payload


def test_mobile_review_status_404_for_unknown_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable_async_research(tmp_path, monkeypatch)

    response = TestClient(app).get("/ask/session/does-not-exist/mobile-review")

    assert response.status_code == 404


def test_posting_a_mobile_review_records_and_returns_the_verdict(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    monkeypatch.setenv("RENDER_GIT_COMMIT", "deployed-sha")
    session_id = "session-mobile-2"
    _complete_job_with_evidence(session_db, session_id, "Does Monster Energy raise blood pressure?")

    response = TestClient(app).post(
        f"/ask/session/{session_id}/mobile-review",
        json={"review": "PASS", "notes": "Confirmed on iPhone Safari."},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["review"] == "PASS"
    assert payload["review_authoritative"] is True
    assert payload["review_build_commit"] == "deployed-sha"
    assert payload["review_history_count"] == 1
    assert payload["remaining_acceptance_debt"] == []
    assert "notes" not in payload

    follow_up = TestClient(app).get(f"/ask/session/{session_id}/mobile-review")
    follow_up_payload = follow_up.json()
    assert follow_up_payload["review"] == "PASS"
    assert follow_up_payload["review_build_commit"] == "deployed-sha"
    assert follow_up_payload["review_history_count"] == 1


def test_posting_a_review_without_a_verified_build_identity_is_not_authoritative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    monkeypatch.delenv("RENDER_GIT_COMMIT", raising=False)
    monkeypatch.delenv("KE_WEB_BUILD_COMMIT", raising=False)
    session_id = "session-mobile-unverified"
    _complete_job_with_evidence(session_db, session_id, "Does Monster Energy raise blood pressure?")

    response = TestClient(app).post(
        f"/ask/session/{session_id}/mobile-review",
        json={"review": "PASS"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["review"] == "PASS"
    assert payload["review_authoritative"] is False
    assert payload["review_build_commit"] == "unknown-build"
    assert payload["remaining_acceptance_debt"] == ["exact_build_identity"]


def test_repeated_mobile_reviews_preserve_prior_history_rather_than_overwrite(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    monkeypatch.setenv("RENDER_GIT_COMMIT", "sha-1")
    session_id = "session-mobile-history"
    _complete_job_with_evidence(session_db, session_id, "Does Monster Energy raise blood pressure?")
    client = TestClient(app)

    first = client.post(
        f"/ask/session/{session_id}/mobile-review",
        json={"review": "FAIL", "notes": "Broken on first pass."},
    )
    assert first.json()["review"] == "FAIL"
    assert first.json()["review_history_count"] == 1

    second = client.post(
        f"/ask/session/{session_id}/mobile-review",
        json={"review": "PASS", "notes": "Fixed, confirmed on retest."},
    )

    assert second.status_code == 200
    payload = second.json()
    assert payload["review"] == "PASS"
    assert payload["review_history_count"] == 2

    from knowledge_engine_web.mobile_review_store import read_mobile_review_history

    history = read_mobile_review_history(str(session_db), session_id)
    assert [entry.review for entry in history] == ["FAIL", "PASS"]


def test_posting_a_mobile_review_before_the_job_is_terminal_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-mobile-running"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="monster-question",
        question="Does Monster Energy raise blood pressure?",
    )

    response = TestClient(app).post(
        f"/ask/session/{session_id}/mobile-review",
        json={"review": "PASS"},
    )

    assert response.status_code == 409


def test_posting_an_invalid_review_value_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-mobile-3"
    _complete_job_with_evidence(session_db, session_id, "Does Monster Energy raise blood pressure?")

    response = TestClient(app).post(
        f"/ask/session/{session_id}/mobile-review",
        json={"review": "MAYBE"},
    )

    assert response.status_code == 400


def test_async_status_reports_the_stage_running_right_now(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from knowledge_engine_ai.copilot.progress_report import ResearchProgressStage
    from knowledge_engine_ai.copilot.stage_updates import ResearchStageUpdate

    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-live-stage"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="live-stage-question",
        question="Does creatine improve maximal strength?",
    )
    research_jobs._mark_running(str(session_db), session_id)
    research_jobs._record_stage(
        str(session_db),
        session_id,
        ResearchStageUpdate(
            schema_version=1,
            sequence=3,
            session_id=session_id,
            stage=ResearchProgressStage.ACQUIRING_SOURCES,
            elapsed_ms=4200,
            detail="acquisition routes: 2",
        ),
    )

    payload = TestClient(app).get(f"/ask/session/{session_id}").json()

    assert payload["terminal"] is False
    stage = payload["current_stage"]
    assert stage["stage"] == "acquiring_sources"
    assert stage["label"] == "Acquiring eligible sources"
    assert stage["sequence"] == 3
    assert stage["elapsed_ms"] == 4200
    assert stage["detail"] == "acquisition routes: 2"


def test_async_status_has_no_current_stage_before_any_announcement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session_db = _enable_async_research(tmp_path, monkeypatch)
    research_jobs.create_research_job(
        str(session_db),
        session_id="session-no-stage",
        research_question_id="no-stage-question",
        question="Does creatine improve maximal strength?",
    )
    payload = TestClient(app).get("/ask/session/session-no-stage").json()
    assert payload["current_stage"] is None


def test_unknown_stage_name_is_never_mislabeled() -> None:
    from knowledge_engine_web.research_session_status import describe_current_stage

    assert describe_current_stage({"stage": "brand_new_future_stage"}) is None
    assert describe_current_stage(None) is None
    assert describe_current_stage({}) is None


def test_async_status_returns_the_labeled_stage_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from knowledge_engine_ai.copilot.progress_report import ResearchProgressStage
    from knowledge_engine_ai.copilot.stage_updates import ResearchStageUpdate

    session_db = _enable_async_research(tmp_path, monkeypatch)
    session_id = "session-route-history"
    research_jobs.create_research_job(
        str(session_db),
        session_id=session_id,
        research_question_id="route-history-question",
        question="Does creatine improve maximal strength?",
    )
    research_jobs._mark_running(str(session_db), session_id)
    for sequence, stage in enumerate(
        (
            ResearchProgressStage.SEARCHING_INDEXED_EVIDENCE,
            ResearchProgressStage.DISCOVERING_SOURCES,
        ),
        start=1,
    ):
        research_jobs._record_stage(
            str(session_db),
            session_id,
            ResearchStageUpdate(
                schema_version=1,
                sequence=sequence,
                session_id=session_id,
                stage=stage,
                elapsed_ms=sequence * 1000,
            ),
        )

    payload = TestClient(app).get(f"/ask/session/{session_id}").json()

    history = payload["current_stage"]["history"]
    assert [entry["stage"] for entry in history] == [
        "searching_indexed_evidence",
        "discovering_sources",
    ]
    assert history[0]["label"] == "Searching indexed evidence"
    assert history[1]["label"] == "Expanding the literature search across scholarly providers"
    assert [entry["elapsed_ms"] for entry in history] == [1000, 2000]


def test_describe_current_stage_history_drops_unknown_and_bad_entries() -> None:
    from knowledge_engine_web.research_session_status import describe_current_stage

    described = describe_current_stage(
        {
            "stage": "acquiring_sources",
            "history": [
                {"stage": "brand_new_future_stage", "sequence": 1},
                "junk",
                {"stage": "acquiring_sources", "sequence": 2, "elapsed_ms": 5},
            ],
        }
    )

    assert described is not None
    history = described["history"]
    assert isinstance(history, list)
    assert [entry["sequence"] for entry in history] == [2]


def test_describe_current_stage_without_history_returns_an_empty_list() -> None:
    from knowledge_engine_web.research_session_status import describe_current_stage

    described = describe_current_stage({"stage": "reretrieving"})
    assert described is not None and described["history"] == []
