from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from knowledge_engine_web.mobile_review_store import (
    NOTES_MAX_LENGTH,
    read_mobile_review,
    read_mobile_review_history,
    record_mobile_review,
)


def _record(
    session_db: Path,
    session_id: str,
    review: str,
    notes: str = "",
    *,
    web_commit: str = "sha-1",
    build_identity_verified: bool = True,
) -> None:
    record_mobile_review(
        str(session_db),
        session_id,
        review,
        notes,
        web_commit=web_commit,
        build_identity_verified=build_identity_verified,
    )


def test_read_returns_none_for_unknown_session(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    assert read_mobile_review(str(session_db), "no-such-session") is None


def test_history_is_empty_for_unknown_session(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    assert read_mobile_review_history(str(session_db), "no-such-session") == []


def test_record_then_read_round_trips(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    _record(session_db, "session-1", "PASS", "Looked correct on iPhone Safari.")
    stored = read_mobile_review(str(session_db), "session-1")

    assert stored is not None
    assert stored.review == "PASS"
    assert stored.notes == "Looked correct on iPhone Safari."
    assert stored.web_commit == "sha-1"
    assert stored.build_identity_verified is True
    assert stored.reviewed_at


def test_recording_again_preserves_the_prior_verdict_in_history(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    _record(session_db, "session-1", "FLAG", "First pass, looked off.", web_commit="sha-1")
    _record(session_db, "session-1", "PASS", "Confirmed correct on retest.", web_commit="sha-2")

    current = read_mobile_review(str(session_db), "session-1")
    assert current is not None
    assert current.review == "PASS"
    assert current.notes == "Confirmed correct on retest."
    assert current.web_commit == "sha-2"

    history = read_mobile_review_history(str(session_db), "session-1")
    assert [entry.review for entry in history] == ["FLAG", "PASS"]
    assert history[0].notes == "First pass, looked off."
    assert history[0].web_commit == "sha-1"
    assert history[1].web_commit == "sha-2"


def test_a_later_pass_never_deletes_an_earlier_fail_or_flag(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    _record(session_db, "session-1", "FAIL", "Broken on first try.")
    _record(session_db, "session-1", "FLAG", "Still suspicious.")
    _record(session_db, "session-1", "PASS", "Fixed and confirmed.")

    history = read_mobile_review_history(str(session_db), "session-1")

    assert [entry.review for entry in history] == ["FAIL", "FLAG", "PASS"]
    assert len(history) == 3


def test_history_is_scoped_per_session(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    _record(session_db, "session-1", "PASS")
    _record(session_db, "session-2", "FAIL")

    assert [entry.review for entry in read_mobile_review_history(str(session_db), "session-1")] == [
        "PASS"
    ]
    assert [entry.review for entry in read_mobile_review_history(str(session_db), "session-2")] == [
        "FAIL"
    ]


def test_build_identity_is_recorded_per_review(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    _record(session_db, "session-1", "PASS", web_commit="", build_identity_verified=False)
    stored = read_mobile_review(str(session_db), "session-1")

    assert stored is not None
    assert stored.web_commit == ""
    assert stored.build_identity_verified is False


def test_notes_are_truncated_to_the_maximum_length(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"

    _record(session_db, "session-1", "FAIL", "x" * (NOTES_MAX_LENGTH + 500))
    stored = read_mobile_review(str(session_db), "session-1")

    assert stored is not None
    assert len(stored.notes) == NOTES_MAX_LENGTH


def _create_pr144_legacy_database(
    session_db: Path, session_id: str, review: str, notes: str, reviewed_at: str
) -> None:
    """Build the exact PR #144 schema/row, byte-for-byte as that merged code shipped it."""

    connection = sqlite3.connect(str(session_db))
    try:
        connection.execute(
            """
            CREATE TABLE web_mobile_reviews (
                session_id TEXT PRIMARY KEY,
                review TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                reviewed_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO web_mobile_reviews (session_id, review, notes, reviewed_at) "
            "VALUES (?, ?, ?, ?)",
            (session_id, review, notes, reviewed_at),
        )
        connection.commit()
    finally:
        connection.close()


def test_legacy_pr144_database_migrates_without_losing_prior_review_evidence(
    tmp_path: Path,
) -> None:
    session_db = tmp_path / "sessions.sqlite3"
    session_id = "legacy-session-1"

    # 1 + 2: the exact PR #144 legacy schema, with one already-recorded verdict.
    _create_pr144_legacy_database(
        session_db, session_id, "FAIL", "Broken before this upgrade.", "2026-09-10T12:00:00+00:00"
    )

    # 3 + 4: invoking the current storage path must migrate without losing that row.
    history_after_migration = read_mobile_review_history(str(session_db), session_id)
    assert len(history_after_migration) == 1
    legacy_entry = history_after_migration[0]
    assert legacy_entry.review == "FAIL"
    assert legacy_entry.notes == "Broken before this upgrade."
    assert legacy_entry.reviewed_at == "2026-09-10T12:00:00+00:00"

    # 5: no trustworthy build identity ever existed for this row -- it must read as
    # unverified, never a fabricated one.
    assert legacy_entry.web_commit == ""
    assert legacy_entry.build_identity_verified is False

    # 6: append a new, build-verified verdict after the upgrade.
    record_mobile_review(
        str(session_db),
        session_id,
        "PASS",
        "Fixed and confirmed after migration.",
        web_commit="post-migration-sha",
        build_identity_verified=True,
    )

    # 7: both the legacy and the new verdict remain, in chronological order.
    history = read_mobile_review_history(str(session_db), session_id)
    assert [entry.review for entry in history] == ["FAIL", "PASS"]
    assert history[0].web_commit == ""
    assert history[0].build_identity_verified is False
    assert history[1].web_commit == "post-migration-sha"
    assert history[1].build_identity_verified is True

    current = read_mobile_review(str(session_db), session_id)
    assert current is not None
    assert current.review == "PASS"


def test_migrating_a_legacy_database_via_the_write_path_also_preserves_history(
    tmp_path: Path,
) -> None:
    """The write path (`record_mobile_review`) must self-heal a legacy database too,
    not only the read path -- a phone reviewer's first action after an upgrade may be
    submitting a new verdict rather than reloading the page."""

    session_db = tmp_path / "sessions.sqlite3"
    session_id = "legacy-session-write-path"
    _create_pr144_legacy_database(
        session_db, session_id, "FLAG", "Needs another look.", "2026-09-10T09:00:00+00:00"
    )

    record_mobile_review(
        str(session_db),
        session_id,
        "PASS",
        "Confirmed fine now.",
        web_commit="sha-after-upgrade",
        build_identity_verified=True,
    )

    history = read_mobile_review_history(str(session_db), session_id)
    assert [entry.review for entry in history] == ["FLAG", "PASS"]
    assert history[0].build_identity_verified is False
    assert history[1].build_identity_verified is True


def test_legacy_migration_is_idempotent_across_repeated_read_and_write_calls(
    tmp_path: Path,
) -> None:
    session_db = tmp_path / "sessions.sqlite3"
    session_id = "legacy-session-2"
    _create_pr144_legacy_database(session_db, session_id, "PASS", "", "2026-09-10T12:00:00+00:00")

    # Trigger the migration path repeatedly, via both reads and a write; none of
    # these should fail, duplicate rows, or disturb already-migrated data.
    read_mobile_review_history(str(session_db), session_id)
    read_mobile_review_history(str(session_db), session_id)
    record_mobile_review(
        str(session_db),
        session_id,
        "FLAG",
        "Second look.",
        web_commit="sha-2",
        build_identity_verified=True,
    )
    read_mobile_review_history(str(session_db), session_id)
    read_mobile_review(str(session_db), session_id)

    history = read_mobile_review_history(str(session_db), session_id)
    assert [entry.review for entry in history] == ["PASS", "FLAG"]


def test_legacy_migration_preserves_multiple_sessions(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"
    connection = sqlite3.connect(str(session_db))
    try:
        connection.execute(
            """
            CREATE TABLE web_mobile_reviews (
                session_id TEXT PRIMARY KEY,
                review TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                reviewed_at TEXT NOT NULL
            )
            """
        )
        connection.executemany(
            "INSERT INTO web_mobile_reviews (session_id, review, notes, reviewed_at) "
            "VALUES (?, ?, ?, ?)",
            [
                ("legacy-a", "PASS", "", "2026-09-10T10:00:00+00:00"),
                ("legacy-b", "FAIL", "Broken.", "2026-09-10T11:00:00+00:00"),
            ],
        )
        connection.commit()
    finally:
        connection.close()

    assert [entry.review for entry in read_mobile_review_history(str(session_db), "legacy-a")] == [
        "PASS"
    ]
    assert [entry.review for entry in read_mobile_review_history(str(session_db), "legacy-b")] == [
        "FAIL"
    ]


def test_migration_refuses_an_unrecognized_schema_rather_than_guess(tmp_path: Path) -> None:
    session_db = tmp_path / "sessions.sqlite3"
    connection = sqlite3.connect(str(session_db))
    try:
        connection.execute(
            "CREATE TABLE web_mobile_reviews (session_id TEXT PRIMARY KEY, some_other_column TEXT)"
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(RuntimeError, match="unrecognized schema"):
        read_mobile_review_history(str(session_db), "any-session")


def test_migration_rejects_a_schema_that_merely_contains_web_commit(tmp_path: Path) -> None:
    """Finding a `web_commit` column is not proof the schema is valid -- only the
    exact append-only column set counts as already-migrated. A table missing other
    required columns (here: `id` and `build_identity_verified`) must be refused,
    not waved through."""

    session_db = tmp_path / "sessions.sqlite3"
    connection = sqlite3.connect(str(session_db))
    try:
        connection.execute(
            """
            CREATE TABLE web_mobile_reviews (
                session_id TEXT PRIMARY KEY,
                review TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '',
                web_commit TEXT NOT NULL DEFAULT '',
                reviewed_at TEXT NOT NULL
            )
            """
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(RuntimeError, match="unrecognized schema"):
        read_mobile_review_history(str(session_db), "any-session")


def test_post_lock_recheck_catches_a_table_migrated_after_the_first_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression test for the exact race this migration must close: two concurrent
    first accesses can both observe the legacy schema before either takes the lock.
    If the second blindly re-migrated after acquiring the lock, it would re-run the
    rename/create/copy/drop sequence against the table the first caller already
    migrated -- silently discarding any build-provenance fields recorded in
    between (the copy step hardcodes web_commit='' / build_identity_verified=0).

    This simulates that interleaving directly: `_table_columns` is patched to
    return a stale legacy reading on its first call (standing in for the
    lock-free fast-path read that happened before another caller's migration
    landed), then falls through to the real, live read for every call after --
    in particular the post-`BEGIN IMMEDIATE` recheck. The real table is already
    fully migrated with a build-verified review by the time this runs. The fix
    must trust only the recheck and no-op; the pre-fix code had no recheck at
    all and would have destroyed that review's real provenance.
    """

    import knowledge_engine_web.mobile_review_store as store

    session_db = tmp_path / "sessions.sqlite3"
    session_id = "race-session"

    # Stands in for "another caller already migrated this database, including
    # recording a real build identity, in the window between this call's stale
    # read and its lock acquisition."
    record_mobile_review(
        str(session_db),
        session_id,
        "PASS",
        "Recorded by the caller that actually held the lock first.",
        web_commit="already-migrated-sha",
        build_identity_verified=True,
    )

    real_table_columns = store._table_columns
    calls: list[frozenset[str]] = []

    def stale_first_read(connection: sqlite3.Connection) -> frozenset[str]:
        if not calls:
            calls.append(store._PR144_LEGACY_COLUMNS)
            return store._PR144_LEGACY_COLUMNS
        result = real_table_columns(connection)
        calls.append(result)
        return result

    monkeypatch.setattr(store, "_table_columns", stale_first_read)

    history = read_mobile_review_history(str(session_db), session_id)

    assert len(calls) == 2, "expected exactly the stale fast-path read plus one post-lock recheck"
    assert calls[0] == store._PR144_LEGACY_COLUMNS
    assert calls[1] == store._APPEND_ONLY_COLUMNS

    # Nothing was lost or re-migrated: the real build identity survives.
    assert [entry.review for entry in history] == ["PASS"]
    assert history[0].web_commit == "already-migrated-sha"
    assert history[0].build_identity_verified is True


@pytest.mark.parametrize(
    ("filename", "uri_alias"),
    [
        ("review#archive.sqlite3", "review"),
        ("review%20archive.sqlite3", "review archive.sqlite3"),
        ("review%23archive.sqlite3", "review#archive.sqlite3"),
    ],
)
@pytest.mark.parametrize("relative", [False, True])
def test_review_history_uses_literal_configured_database_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    uri_alias: str,
    relative: bool,
) -> None:
    session_db = tmp_path / filename
    decoy_db = tmp_path / uri_alias

    _record(session_db, "session-1", "FLAG", web_commit="original-build")
    _record(session_db, "session-1", "PASS", web_commit="retested-build")
    _record(decoy_db, "session-1", "FAIL", web_commit="wrong-build")

    configured_db = session_db
    if relative:
        monkeypatch.chdir(tmp_path)
        configured_db = Path(filename)

    history = read_mobile_review_history(str(configured_db), "session-1")
    assert [(entry.review, entry.web_commit) for entry in history] == [
        ("FLAG", "original-build"),
        ("PASS", "retested-build"),
    ]
    current = read_mobile_review(str(configured_db), "session-1")
    assert current is not None
    assert current.web_commit == "retested-build"


def test_review_history_does_not_create_a_uri_alias(tmp_path: Path) -> None:
    session_db = tmp_path / "review#archive.sqlite3"
    uri_alias = tmp_path / "review"
    _record(session_db, "session-1", "FLAG")

    history = read_mobile_review_history(str(session_db), "session-1")
    assert not uri_alias.exists()
    assert [entry.review for entry in history] == ["FLAG"]
