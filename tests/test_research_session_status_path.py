from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from knowledge_engine_web.research_session_status import read_session_status


def _seed_session(path: Path, question: str) -> None:
    """Minimal persisted polling schema; no AI runtime or provider needed."""
    with sqlite3.connect(path) as connection:
        connection.executescript(
            """
            CREATE TABLE research_sessions (
                session_id TEXT, user_question_original TEXT, status TEXT,
                created_at TEXT, updated_at TEXT
            );
            CREATE TABLE research_events (
                session_id TEXT, workflow_node TEXT, sequence_number INTEGER
            );
            """
        )
        connection.execute(
            "INSERT INTO research_sessions VALUES (?, ?, ?, ?, ?)",
            ("same-session", question, "running", "now", "now"),
        )


@pytest.mark.parametrize(
    ("filename", "decoy"),
    [
        ("sessions.sqlite3", None),
        ("sessions#archive.sqlite3", "sessions"),
        ("sessions%23.sqlite3", "sessions#.sqlite3"),
        ("sessions with spaces.sqlite3", None),
    ],
)
@pytest.mark.parametrize("relative", [False, True])
def test_polling_uses_literal_database_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    decoy: str | None,
    relative: bool,
) -> None:
    database = tmp_path / filename
    _seed_session(database, "Correct question")
    if decoy is not None:
        _seed_session(tmp_path / decoy, "Wrong database")
    monkeypatch.chdir(tmp_path)
    path = Path(filename) if relative else database

    result = read_session_status(str(path), "same-session")

    assert result is not None
    assert result.question == "Correct question"
    assert result.status == "running"
    assert read_session_status(str(path), "missing-session") is None
