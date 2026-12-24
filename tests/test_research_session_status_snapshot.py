from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from knowledge_engine_web.research_session_status import read_session_status


def test_session_header_and_events_share_one_read_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Commit completion between the two real SELECTs, with no timing sleeps."""
    database = tmp_path / "sessions.sqlite3"
    connect = sqlite3.connect
    writer = connect(database)
    try:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.executescript(
            """
            CREATE TABLE research_sessions (
                session_id TEXT, user_question_original TEXT, status TEXT,
                created_at TEXT, updated_at TEXT
            );
            CREATE TABLE research_events (
                session_id TEXT, workflow_node TEXT, sequence_number INTEGER
            );
            INSERT INTO research_sessions VALUES (
                'session', 'Question', 'running', 'start', 'start'
            );
            INSERT INTO research_events VALUES (
                'session', 'retrieval_and_evidence_intelligence', 1
            );
            """
        )
        writer.commit()
        committed = False

        class InterleavedConnection(sqlite3.Connection):
            def execute(self, sql: str, parameters: Any = (), /) -> sqlite3.Cursor:
                nonlocal committed
                if sql.startswith("SELECT workflow_node") and not committed:
                    with writer:
                        writer.execute(
                            "UPDATE research_sessions SET status = 'completed', "
                            "updated_at = 'end' WHERE session_id = 'session'"
                        )
                        writer.execute(
                            "INSERT INTO research_events VALUES ('session', 'synthesis', 2)"
                        )
                    committed = True
                return super().execute(sql, parameters)

        def poll_connect(database: str, *, uri: bool = False) -> sqlite3.Connection:
            return connect(database, uri=uri, factory=InterleavedConnection)

        monkeypatch.setattr(sqlite3, "connect", poll_connect)

        first = read_session_status(str(database), "session")
        assert committed
        assert first is not None
        assert (first.status, first.terminal, first.updated_at) == ("running", False, "start")
        assert first.event_count == 1
        assert first.latest_workflow_node == "retrieval_and_evidence_intelligence"

        second = read_session_status(str(database), "session")
        assert second is not None
        assert (second.status, second.terminal, second.updated_at) == ("completed", True, "end")
        assert second.event_count == 2
        assert second.latest_workflow_node == "synthesis"
    finally:
        writer.close()
