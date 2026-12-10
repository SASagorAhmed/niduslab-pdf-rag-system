"""Offline unit tests for dynamic cPanel/standard MySQL connection and migration helpers."""

from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import history_db
from app.config import BACKEND_DIR


def test_configured_db_name_accepts_cpanel_name_and_rejects_invalid():
    assert history_db.configured_db_name({"DB_NAME": "hpcalumn_niduslabai"}) == "hpcalumn_niduslabai"
    for bad in ("", "   ", "db; DROP TABLE x", "bad-name"):
        with pytest.raises(ValueError):
            history_db.configured_db_name({"DB_NAME": bad})


def test_connect_supports_cpanel_mysql_without_ca_cert(monkeypatch):
    executed = []
    calls = {}

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params=None):
            executed.append((sql, params))

        def fetchone(self):
            return {"name": "hpcalumn_niduslabai"}

    class FakeConnection:
        def __init__(self):
            self.committed = False
            self.closed = False

        def cursor(self):
            return FakeCursor()

        def commit(self):
            self.committed = True

        def close(self):
            self.closed = True

    fake_conn = FakeConnection()

    def fake_connect(**kwargs):
        calls.update(kwargs)
        return fake_conn

    monkeypatch.setattr(history_db, "db_settings", lambda: {
        "DB_HOST": "localhost",
        "DB_PORT": "3306",
        "DB_NAME": "hpcalumn_niduslabai",
        "DB_USER": "hpcalumn_niduslabaiuser",
        "DB_PASSWORD": "placeholder-test-only",
    })
    monkeypatch.setattr(history_db.pymysql, "connect", fake_connect)
    history_db.reset_pool()

    with history_db.connect() as cursor:
        assert cursor is not None
    assert calls["host"] == "localhost"
    assert calls["port"] == 3306
    assert calls["database"] == "hpcalumn_niduslabai"
    assert calls["charset"] == "utf8mb4"
    assert "ssl" not in calls
    assert fake_conn.committed and not fake_conn.closed
    assert any("SET SESSION time_zone = '+00:00'" in sql for sql, _ in executed)

    # Second connect() reuses the warm pooled connection without re-opening or re-running setup SQL
    setup_count = len(executed)
    connect_calls = 0

    def fail_if_reopened(**kwargs):
        nonlocal connect_calls
        connect_calls += 1
        return fake_conn

    monkeypatch.setattr(history_db.pymysql, "connect", fail_if_reopened)
    with history_db.connect() as cursor:
        assert cursor is not None
    assert connect_calls == 0 and len(executed) == setup_count
    history_db.reset_pool()
    assert fake_conn.closed


def test_schema_sql_matches_all_five_required_tables():
    schema_text = (BACKEND_DIR / "database" / "schema.sql").read_text(encoding="utf-8")
    migration_text = (BACKEND_DIR / "migrations" / "001_chat_history.sql").read_text(encoding="utf-8")
    for table in ("anonymous_users", "conversations", "messages", "message_sources", "message_figures"):
        assert f"CREATE TABLE IF NOT EXISTS {table}" in schema_text
        assert f"CREATE TABLE IF NOT EXISTS {table}" in migration_text
    assert schema_text.count("ENGINE=InnoDB DEFAULT CHARSET=utf8mb4") == 5
