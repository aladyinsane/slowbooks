"""SQLite connection and schema.

One file, on the user's disk, that they own. See
docs/decisions/0001-local-first-sqlite.md.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 1

# The balance and immutability invariants live in the database itself rather than in
# application code. Principle 6: correct by construction, not by user diligence -- and
# not by remembering to call the right helper. Nothing that speaks SQLite to this file
# can post unbalanced books, including a future us with a migration script.
SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id             INTEGER PRIMARY KEY,
    code           TEXT NOT NULL UNIQUE,
    name           TEXT NOT NULL,
    type           TEXT NOT NULL CHECK (type IN
                       ('asset','liability','equity','revenue','expense')),
    normal_balance TEXT NOT NULL CHECK (normal_balance IN ('debit','credit')),
    is_active      INTEGER NOT NULL DEFAULT 1,
    description    TEXT
);

CREATE TABLE IF NOT EXISTS journal_entries (
    id                INTEGER PRIMARY KEY,
    entry_date        TEXT NOT NULL,          -- ISO-8601 YYYY-MM-DD
    description       TEXT NOT NULL,
    source            TEXT NOT NULL DEFAULT 'manual',
    reverses_entry_id INTEGER REFERENCES journal_entries(id),
    posted_at         TEXT,                   -- NULL = draft, still mutable
    created_at        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_entries_date ON journal_entries(entry_date);

-- amount_minor is signed integer cents: positive = debit, negative = credit.
-- One signed column beats two nullable ones, and it makes the balance check a
-- plain SUM(...) = 0. See ADR 0003.
CREATE TABLE IF NOT EXISTS journal_lines (
    id           INTEGER PRIMARY KEY,
    entry_id     INTEGER NOT NULL REFERENCES journal_entries(id) ON DELETE CASCADE,
    account_id   INTEGER NOT NULL REFERENCES accounts(id),
    amount_minor INTEGER NOT NULL CHECK (amount_minor <> 0),
    memo         TEXT
);

CREATE INDEX IF NOT EXISTS idx_lines_entry   ON journal_lines(entry_id);
CREATE INDEX IF NOT EXISTS idx_lines_account ON journal_lines(account_id);

CREATE TABLE IF NOT EXISTS import_batches (
    id          INTEGER PRIMARY KEY,
    filename    TEXT NOT NULL,
    account_id  INTEGER NOT NULL REFERENCES accounts(id),
    imported_at TEXT NOT NULL DEFAULT (datetime('now')),
    row_count   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS staged_transactions (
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

CREATE INDEX IF NOT EXISTS idx_staged_fingerprint ON staged_transactions(fingerprint);
CREATE INDEX IF NOT EXISTS idx_staged_batch       ON staged_transactions(batch_id);

CREATE TABLE IF NOT EXISTS rules (
    id         INTEGER PRIMARY KEY,
    priority   INTEGER NOT NULL DEFAULT 100,
    match_type TEXT NOT NULL CHECK (match_type IN ('contains','regex','exact')),
    pattern    TEXT NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    -- Sign constraint lets one pattern mean different things by direction: a SQUARE
    -- debit is a fee, a SQUARE credit is revenue. 'any' when direction is irrelevant.
    applies_to TEXT NOT NULL DEFAULT 'any' CHECK (applies_to IN ('any','debit','credit')),
    is_builtin INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_rules_priority ON rules(priority);

-- Posting is the moment a draft becomes a financial fact. That is exactly where the
-- balance check belongs: drafts may be lopsided while being built, posted entries
-- may never be.
CREATE TRIGGER IF NOT EXISTS trg_entry_must_balance_on_post
BEFORE UPDATE OF posted_at ON journal_entries
WHEN NEW.posted_at IS NOT NULL AND OLD.posted_at IS NULL
BEGIN
    SELECT RAISE(ABORT, 'unbalanced journal entry: debits must equal credits')
    WHERE (SELECT COALESCE(SUM(amount_minor), 0)
             FROM journal_lines WHERE entry_id = NEW.id) <> 0;

    SELECT RAISE(ABORT, 'journal entry must have at least two lines')
    WHERE (SELECT COUNT(*) FROM journal_lines WHERE entry_id = NEW.id) < 2;
END;

-- Append-only. Corrections are reversing entries, never rewrites. See ADR 0004.
CREATE TRIGGER IF NOT EXISTS trg_posted_entries_immutable
BEFORE UPDATE ON journal_entries
WHEN OLD.posted_at IS NOT NULL
     AND (NEW.entry_date <> OLD.entry_date
          OR NEW.posted_at IS NOT OLD.posted_at
          OR NEW.id <> OLD.id)
BEGIN
    SELECT RAISE(ABORT, 'posted journal entries are immutable; post a reversal instead');
END;

CREATE TRIGGER IF NOT EXISTS trg_posted_entries_no_delete
BEFORE DELETE ON journal_entries
WHEN OLD.posted_at IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'posted journal entries cannot be deleted; post a reversal instead');
END;

CREATE TRIGGER IF NOT EXISTS trg_posted_lines_immutable
BEFORE UPDATE ON journal_lines
WHEN (SELECT posted_at FROM journal_entries WHERE id = OLD.entry_id) IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'lines of a posted entry are immutable; post a reversal instead');
END;

CREATE TRIGGER IF NOT EXISTS trg_posted_lines_no_insert
BEFORE INSERT ON journal_lines
WHEN (SELECT posted_at FROM journal_entries WHERE id = NEW.entry_id) IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'cannot add lines to a posted entry');
END;

CREATE TRIGGER IF NOT EXISTS trg_posted_lines_no_delete
BEFORE DELETE ON journal_lines
WHEN (SELECT posted_at FROM journal_entries WHERE id = OLD.entry_id) IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'cannot delete lines from a posted entry');
END;
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open (creating if needed) a SlowBooks database.

    check_same_thread=False because FastAPI runs sync endpoints in a threadpool, so a
    cached connection is legitimately used from whichever worker thread picks up the
    request. SQLite itself serializes access; the guard we are lifting is Python's,
    not the database's. Safe here specifically because ADR 0001 makes this a
    single-user app with one writer -- if we ever go multi-user, this line needs a
    connection pool rather than a bigger comment.
    """
    conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def initialize(conn: sqlite3.Connection) -> None:
    """Create the schema and seed the default chart of accounts if empty."""
    conn.executescript(SCHEMA)
    conn.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('version', ?)",
        (str(SCHEMA_VERSION),),
    )

    from slowbooks import accounts, categorize

    if conn.execute("SELECT COUNT(*) AS n FROM accounts").fetchone()["n"] == 0:
        accounts.seed_default_chart(conn)
        categorize.seed_starter_rules(conn)
