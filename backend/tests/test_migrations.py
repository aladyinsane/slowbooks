"""Migration tests.

ADR 0001 promises the user owns their file and it keeps working. An upgrade that
requires them to start over would break that promise more thoroughly than any outage,
so migrations get real tests rather than hopeful ones.
"""

from __future__ import annotations

import sqlite3

import pytest

from slowbooks import categorize, db, settings
from slowbooks.importing import csv_import

# The v1 shape of the table this migration touches, as actually shipped in PR #1.
V1_STAGED_TABLE = """
CREATE TABLE staged_transactions (
    id                  INTEGER PRIMARY KEY,
    batch_id            INTEGER NOT NULL REFERENCES import_batches(id) ON DELETE CASCADE,
    account_id          INTEGER NOT NULL REFERENCES accounts(id),
    txn_date            TEXT NOT NULL,
    description         TEXT NOT NULL,
    amount_minor        INTEGER NOT NULL,
    fingerprint         TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending','posted','duplicate','ignored')),
    suggested_account_id INTEGER REFERENCES accounts(id),
    suggested_reason    TEXT,
    posted_entry_id     INTEGER REFERENCES journal_entries(id)
);
"""


def _make_v1_database(path) -> None:
    """Build a database that looks like it was written by the v1 schema."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    # Full current schema minus the v2 column, which is what a real v1 file looks like.
    schema_v1 = db.SCHEMA.replace(
        """    suggested_account_id INTEGER REFERENCES accounts(id),
    suggested_reason    TEXT,
    -- Which rule produced the suggestion. Lets the UI distinguish a starter guess from
    -- something the user taught us, which ADR 0006 requires -- storing only the
    -- resulting account throws away exactly the fact that matters most.
    --
    -- ON DELETE SET NULL: deleting a rule must not be blocked by, or destroy, a staged
    -- row that happens to cite it. The suggestion survives; only its provenance is lost.
    suggested_rule_id   INTEGER REFERENCES rules(id) ON DELETE SET NULL,
    posted_entry_id     INTEGER REFERENCES journal_entries(id)""",
        """    suggested_account_id INTEGER REFERENCES accounts(id),
    suggested_reason    TEXT,
    posted_entry_id     INTEGER REFERENCES journal_entries(id)""",
    )
    conn.executescript(schema_v1)
    conn.execute("INSERT INTO schema_meta (key, value) VALUES ('version', '1')")
    conn.commit()
    conn.close()


def test_fixture_really_is_v1(tmp_path):
    """Guard the guard: if this fails, the migration test below proves nothing."""
    path = tmp_path / "v1.db"
    _make_v1_database(path)
    conn = sqlite3.connect(str(path))
    columns = {row[1] for row in conn.execute("PRAGMA table_info(staged_transactions)")}
    conn.close()
    assert "suggested_rule_id" not in columns
    assert "suggested_account_id" in columns


def test_v1_database_migrates_to_v2(tmp_path):
    path = tmp_path / "v1.db"
    _make_v1_database(path)

    conn = db.connect(path)
    db.initialize(conn)

    columns = {row["name"] for row in conn.execute("PRAGMA table_info(staged_transactions)")}
    assert "suggested_rule_id" in columns
    assert conn.execute(
        "SELECT value FROM schema_meta WHERE key = 'version'"
    ).fetchone()["value"] == str(db.SCHEMA_VERSION)
    conn.close()


def test_migrated_database_is_fully_functional(tmp_path):
    """A migration that leaves the app broken is not a migration."""
    path = tmp_path / "v1.db"
    _make_v1_database(path)

    conn = db.connect(path)
    db.initialize(conn)

    account_id = conn.execute("SELECT id FROM accounts WHERE code = '1000'").fetchone()["id"]
    result = csv_import.import_csv(
        conn,
        "Date,Description,Amount\n2026-01-15,STAPLES 00123,-45.00\n",
        "chase.csv",
        account_id,
    )
    assert result["from_starter_rules"] == 1
    assert result["warn_about_starter_rules"] is True
    conn.close()


def test_migration_is_idempotent(tmp_path):
    path = tmp_path / "v1.db"
    _make_v1_database(path)

    for _ in range(3):
        conn = db.connect(path)
        db.initialize(conn)  # must not raise "duplicate column name"
        conn.close()

    conn = db.connect(path)
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(staged_transactions)")]
    assert columns.count("suggested_rule_id") == 1
    conn.close()


def test_migration_preserves_existing_data(tmp_path):
    path = tmp_path / "v1.db"
    _make_v1_database(path)

    # Seed a v1 file with real content, the way a user's book would already be.
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        INSERT INTO accounts (code, name, type, normal_balance)
             VALUES ('1000', 'Business Checking', 'asset', 'debit');
        INSERT INTO import_batches (id, filename, account_id, row_count)
             VALUES (1, 'old.csv', 1, 1);
        INSERT INTO staged_transactions
             (batch_id, account_id, txn_date, description, amount_minor, fingerprint)
             VALUES (1, 1, '2026-01-15', 'PRE-EXISTING ROW', -1234, 'abc123');
        """
    )
    conn.commit()
    conn.close()

    conn = db.connect(path)
    db.initialize(conn)

    row = conn.execute(
        "SELECT description, amount_minor, suggested_rule_id FROM staged_transactions"
    ).fetchone()
    assert row["description"] == "PRE-EXISTING ROW"
    assert row["amount_minor"] == -1234
    assert row["suggested_rule_id"] is None  # new column, no provenance to backfill
    conn.close()


def test_fresh_database_is_created_at_current_version(tmp_path):
    conn = db.connect(tmp_path / "fresh.db")
    db.initialize(conn)
    assert conn.execute(
        "SELECT value FROM schema_meta WHERE key = 'version'"
    ).fetchone()["value"] == str(db.SCHEMA_VERSION)
    conn.close()


def test_refuses_to_write_to_a_newer_book(tmp_path):
    """Silently writing to a book from a newer build could corrupt it.

    Refusing is the conservative option and matches ADR 0004's instinct: never quietly
    damage a financial record.
    """
    path = tmp_path / "future.db"
    conn = db.connect(path)
    db.initialize(conn)
    conn.execute("UPDATE schema_meta SET value = '99' WHERE key = 'version'")
    conn.close()

    conn = db.connect(path)
    with pytest.raises(RuntimeError, match="newer SlowBooks"):
        db.initialize(conn)
    conn.close()


def test_settings_survive_a_reopen(tmp_path):
    path = tmp_path / "book.db"
    conn = db.connect(path)
    db.initialize(conn)
    settings.set_bool(conn, settings.STARTER_RULES_ACKNOWLEDGED, True)
    conn.close()

    # Acknowledgement lives in the book, so it travels with the file (ADR 0006).
    conn = db.connect(path)
    db.initialize(conn)
    assert settings.get_bool(conn, settings.STARTER_RULES_ACKNOWLEDGED) is True
    conn.close()


def test_reinitializing_does_not_duplicate_starter_rules(tmp_path):
    path = tmp_path / "book.db"
    conn = db.connect(path)
    db.initialize(conn)
    before = conn.execute("SELECT COUNT(*) AS n FROM rules").fetchone()["n"]
    conn.close()

    conn = db.connect(path)
    db.initialize(conn)
    after = conn.execute("SELECT COUNT(*) AS n FROM rules").fetchone()["n"]
    conn.close()

    assert before == after == len(categorize.rules.STARTER_RULES)
