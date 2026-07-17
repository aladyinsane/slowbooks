"""The register: one account, in date order, with a running balance.

The shape of a bank statement, because that is the document our user has been reading
their whole life. See ADR 0012.

Not a journal (every entry, both sides, debits and credits) -- that vocabulary is
exactly what ADR 0004 keeps off-screen. Not a general ledger either; the export already
serves that to the audience that wants it (ADR 0008).
"""

from __future__ import annotations

import sqlite3
from datetime import date

from slowbooks import money
from slowbooks.money import Minor


def _opening_balance(
    conn: sqlite3.Connection, account_id: int, start: str | None
) -> Minor:
    """What the account held before the window opens.

    Without this the running balance would start at zero mid-year and every figure on
    the page would be wrong -- plausibly wrong, which is the dangerous kind.
    """
    if start is None:
        return 0
    row = conn.execute(
        """SELECT COALESCE(SUM(l.amount_minor), 0) AS balance
             FROM journal_lines l
             JOIN journal_entries e ON e.id = l.entry_id
            WHERE l.account_id = ? AND e.posted_at IS NOT NULL
              AND e.entry_date < ?""",
        (account_id, start),
    ).fetchone()
    return row["balance"]


def register(
    conn: sqlite3.Connection,
    account_id: int,
    *,
    start: date | str | None = None,
    end: date | str | None = None,
    query: str | None = None,
) -> dict[str, object]:
    """One account's transactions, with a running balance.

    `query` filters on description and memo. Substring, not full-text -- see ADR 0012;
    "can't search for keywords in transactions" is a named QuickBooks complaint and this
    is the cheap 80% of answering it.
    """
    from slowbooks import accounts

    account = accounts.by_id(conn, account_id)
    start_iso = start.isoformat() if isinstance(start, date) else start
    end_iso = end.isoformat() if isinstance(end, date) else end

    sql = """
        SELECT e.id AS entry_id, e.entry_date, e.description, e.source,
               l.amount_minor, l.memo, l.reconciliation_id,
               e.reverses_entry_id,
               (SELECT GROUP_CONCAT(a2.code || ' ' || a2.name, ', ')
                  FROM journal_lines l2
                  JOIN accounts a2 ON a2.id = l2.account_id
                 WHERE l2.entry_id = e.id AND l2.account_id <> l.account_id
               ) AS other_side
          FROM journal_lines l
          JOIN journal_entries e ON e.id = l.entry_id
         WHERE l.account_id = ? AND e.posted_at IS NOT NULL
    """
    params: list[object] = [account_id]

    if start_iso:
        sql += " AND e.entry_date >= ?"
        params.append(start_iso)
    if end_iso:
        sql += " AND e.entry_date <= ?"
        params.append(end_iso)
    if query:
        sql += " AND (e.description LIKE ? OR l.memo LIKE ?)"
        like = f"%{query}%"
        params.extend([like, like])

    # (date, entry_id) and never insertion order: a running balance means nothing unless
    # the order is stable, and a backdated import would silently reshuffle the page.
    sql += " ORDER BY e.entry_date, e.id"

    rows = conn.execute(sql, params).fetchall()

    # The opening balance ignores `query` on purpose. A filtered register is a search
    # result, not a statement -- carrying a running balance through it would produce
    # numbers that look authoritative and mean nothing.
    running = _opening_balance(conn, account_id, start_iso)
    opening = running

    lines = []
    for row in rows:
        running += row["amount_minor"]
        lines.append({
            "entry_id": row["entry_id"],
            "date": row["entry_date"],
            "description": row["description"],
            "memo": row["memo"],
            "other_side": row["other_side"],
            "amount_minor": row["amount_minor"],
            "amount": money.format(row["amount_minor"]),
            "running_balance_minor": None if query else running,
            "running_balance": None if query else money.format(running),
            "source": row["source"],
            "is_reversal": row["reverses_entry_id"] is not None,
            "reconciled": row["reconciliation_id"] is not None,
        })

    total = sum(int(line["amount_minor"]) for line in lines)

    return {
        "account": {
            "id": account.id,
            "code": account.code,
            "name": account.name,
            "type": account.type,
        },
        "start": start_iso,
        "end": end_iso,
        "query": query,
        # Suppressed for a filtered view, for the reason above.
        "is_filtered": bool(query),
        "opening_balance_minor": None if query else opening,
        "opening_balance": None if query else money.format(opening),
        "closing_balance_minor": None if query else running,
        "closing_balance": None if query else money.format(running),
        "total_minor": total,
        "total": money.format(total),
        "count": len(lines),
        "lines": lines,
    }
