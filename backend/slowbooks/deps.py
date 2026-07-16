"""Database wiring for the API.

Single-user and local, so one connection for the process is the honest model. Nothing
here would survive a move to multi-user -- and per ADR 0001 that is a deliberate
trade, not an oversight.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

from slowbooks import db

_connection: sqlite3.Connection | None = None

# FastAPI serves sync endpoints from a threadpool, so concurrent first requests race to
# build the connection. Without this lock they each open one and fight over schema
# setup -- "database is locked" on the very first page load, then fine forever after,
# which is the most annoying shape a bug can have.
_connection_lock = threading.Lock()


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
    # Double-checked locking: the fast path stays lock-free for every request after the
    # first, which is all of them.
    if _connection is None:
        with _connection_lock:
            if _connection is None:
                path = database_path()
                path.parent.mkdir(parents=True, exist_ok=True)
                connection = db.connect(path)
                db.initialize(connection)
                # Publish only once fully initialized, so a racing thread can never
                # see a connection whose schema is still being created.
                _connection = connection
    return _connection


def reset_connection() -> None:
    """Drop the cached connection. For tests and for switching books."""
    global _connection
    with _connection_lock:
        if _connection is not None:
            _connection.close()
        _connection = None
