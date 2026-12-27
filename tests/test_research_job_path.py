from __future__ import annotations

from pathlib import Path

import pytest

from knowledge_engine_web.research_jobs import create_research_job, read_research_job


@pytest.mark.parametrize(
    ("filename", "alias"),
    [
        ("jobs#fragment.sqlite3", "jobs"),
        ("jobs%23literal.sqlite3", "jobs#literal.sqlite3"),
    ],
)
@pytest.mark.parametrize("relative", [False, True])
@pytest.mark.parametrize("alias_exists", [False, True])
def test_research_job_poll_uses_literal_configured_database(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    alias: str,
    relative: bool,
    alias_exists: bool,
) -> None:
    database = tmp_path / filename
    alias_path = tmp_path / alias
    create_research_job(
        str(database), session_id="job", research_question_id="target", question="Target question"
    )
    if alias_exists:
        create_research_job(
            str(alias_path),
            session_id="job",
            research_question_id="other",
            question="Other question",
        )

    original = database.read_bytes()
    alias_original = alias_path.read_bytes() if alias_exists else None
    monkeypatch.chdir(tmp_path)
    view = read_research_job(filename if relative else str(database), "job")

    assert view is not None
    assert (view.research_question_id, view.question, view.status) == (
        "target",
        "Target question",
        "queued",
    )
    assert database.read_bytes() == original
    if alias_original is not None:
        assert alias_path.read_bytes() == alias_original
    else:
        assert not alias_path.exists()
