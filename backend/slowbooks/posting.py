"""Turning staged transactions into journal entries.

This is the boundary between the mutable zone (staged rows the user can freely edit)
and the permanent record (posted, immutable, append-only entries). See ADR 0004.
"""

from __future__ import annotations

import sqlite3

from slowbooks import accounts, ledger


class PostingError(Exception):
    pass


def post_staged(
    conn: sqlite3.Connection,
    staged_id: int,
    account_id: int | None = None,
) -> int:
    """Post one staged transaction. Returns the journal entry id.

    `account_id` is the *category* -- the other side of the entry. The bank account
    side is implied by which statement the row came from. Falls back to the rule
    suggestion, then to Uncategorized.

    The two-sided entry is built here so the user never has to think in debits and
    credits (principle 2): they pick "Office Supplies" and the second line follows.
    """
    row = conn.execute(
        """SELECT id, account_id, txn_date, description, amount_minor, status,
                  suggested_account_id
             FROM staged_transactions WHERE id = ?""",
        (staged_id,),
    ).fetchone()

    if row is None:
        raise PostingError(f"no staged transaction with id {staged_id}")
    if row["status"] == "posted":
        raise PostingError(f"staged transaction {staged_id} is already posted")
    if row["status"] == "ignored":
        raise PostingError(f"staged transaction {staged_id} is ignored")

    amount = row["amount_minor"]
    bank_account_id = row["account_id"]

    category_id = account_id or row["suggested_account_id"] or _fallback_category(conn, amount)
    if category_id == bank_account_id:
        raise PostingError("a transaction cannot be categorized to its own bank account")

    # Money in: debit the bank account (asset up), credit the category (revenue up).
    # Money out: credit the bank account (asset down), debit the category (expense up).
    # For a credit-card account the bank side is a liability, and the same signed
    # arithmetic gives the right answer -- a charge credits the liability, i.e. raises
    # what you owe. This is why the ledger stores signed amounts rather than a
    # debit/credit enum: one code path, no special cases per account type.
    if amount > 0:
        lines = [
            ledger.debit(bank_account_id, amount, row["description"]),
            ledger.credit(category_id, amount, row["description"]),
        ]
    else:
        lines = [
            ledger.debit(category_id, -amount, row["description"]),
            ledger.credit(bank_account_id, -amount, row["description"]),
        ]

    entry_id = ledger.post(
        conn, row["txn_date"], row["description"], lines, source="import",
    )

    if account_id is not None:
        # The user named this category themselves, so it is no longer our guess. Leaving
        # the old provenance would make a corrected row keep claiming "starter rule" --
        # which is precisely the lie ADR 0006 exists to prevent, and worse than saying
        # nothing, because the badge is what the user relies on to know what to check.
        conn.execute(
            """UPDATE staged_transactions
                  SET status = 'posted', posted_entry_id = ?,
                      suggested_account_id = ?, suggested_rule_id = NULL,
                      suggested_reason = 'you chose this category'
                WHERE id = ?""",
            (entry_id, category_id, staged_id),
        )
    else:
        # Accepted as-is (e.g. "accept all"). The suggestion stands, and so does the
        # record of where it came from -- accepting a guess does not make it not a guess.
        conn.execute(
            """UPDATE staged_transactions SET status = 'posted', posted_entry_id = ?
                WHERE id = ?""",
            (entry_id, staged_id),
        )
    return entry_id


def post_batch(conn: sqlite3.Connection, batch_id: int) -> dict[str, int]:
    """Post every pending row in a batch that has a category.

    Rows with no suggestion are deliberately left pending rather than dumped into
    Uncategorized: silently burying unknowns in a catch-all account is how books rot.
    Surfacing them is the honest move, and the user can bulk-assign.
    """
    pending = conn.execute(
        """SELECT id FROM staged_transactions
            WHERE batch_id = ? AND status = 'pending'
              AND suggested_account_id IS NOT NULL
            ORDER BY txn_date, id""",
        (batch_id,),
    ).fetchall()

    posted = 0
    for row in pending:
        post_staged(conn, row["id"])
        posted += 1

    remaining = conn.execute(
        """SELECT COUNT(*) AS n FROM staged_transactions
            WHERE batch_id = ? AND status = 'pending'""",
        (batch_id,),
    ).fetchone()["n"]

    return {"posted": posted, "still_pending": remaining}


def _fallback_category(conn: sqlite3.Connection, amount_minor: int) -> int:
    code = (
        accounts.UNCATEGORIZED_REVENUE_CODE
        if amount_minor > 0
        else accounts.UNCATEGORIZED_EXPENSE_CODE
    )
    return accounts.by_code(conn, code).id
