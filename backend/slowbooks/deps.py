"""Database wiring for the API.

Single-user and local, so one connection for the process is the honest model. Nothing
here would survive a move to multi-user -- and per ADR 0001 that is a deliberate
trade, not an oversight.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from slowbooks import db

_connection: sqlite3.Connection | None = None


def database_path() -> Path:
    """Where the user's books live.

    A path they can see, copy, and back up. That is the whole product promise
    (ADR 0001), so it is deliberately not hidden in an app-data folder.
    """
    override = os.environ.get("SLOWBOOKS_DB")
    if override:
        return Path(override)
    return Path.home() / "slowbooks.db"


def get_db() -> sqlite3.Connection:
    global _connection
    if _connection is None:
        path = database_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        _connection = db.connect(path)
        db.initialize(_connection)
    return _connection


def reset_connection() -> None:
    """Drop the cached connection. For tests and for switching books."""
    global _connection
    if _connection is not None:
        _connection.close()
    _connection = None
