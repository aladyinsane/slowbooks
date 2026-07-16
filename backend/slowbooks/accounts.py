"""Chart of accounts.

Numbering follows the convention accountants already expect (see
docs/research/gaap-notes.md), so the codes sort correctly and a CPA recognizes the
shape on sight.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

ASSET = "asset"
LIABILITY = "liability"
EQUITY = "equity"
REVENUE = "revenue"
EXPENSE = "expense"

DEBIT = "debit"
CREDIT = "credit"

# Which way each account type naturally leans. This table *is* the debit/credit rule
# from gaap-notes.md, encoded once so no other module has to remember it.
NORMAL_BALANCE = {
    ASSET: DEBIT,
    EXPENSE: DEBIT,
    LIABILITY: CREDIT,
    EQUITY: CREDIT,
    REVENUE: CREDIT,
}

# Account ranges by type, per the standard convention.
TYPE_RANGES = {
    ASSET: (1000, 1999),
    LIABILITY: (2000, 2999),
    EQUITY: (3000, 3999),
    REVENUE: (4000, 4999),
    EXPENSE: (5000, 6999),  # 5000s COGS, 6000s operating expenses
}


@dataclass(frozen=True)
class Account:
    id: int
    code: str
    name: str
    type: str
    normal_balance: str


# A default chart that is good enough to ignore on day one. A new user should never
# face an empty screen, but every line here is editable -- research is explicit that a
# flexible chart is what lets the software keep up with a growing business.
DEFAULT_CHART: list[tuple[str, str, str]] = [
    # Assets
    ("1000", "Business Checking", ASSET),
    ("1010", "Business Savings", ASSET),
    ("1100", "Accounts Receivable", ASSET),
    ("1200", "Undeposited Funds", ASSET),
    ("1500", "Equipment", ASSET),
    ("1510", "Accumulated Depreciation", ASSET),
    # Liabilities
    ("2000", "Accounts Payable", LIABILITY),
    ("2100", "Credit Card Payable", LIABILITY),
    ("2200", "Sales Tax Payable", LIABILITY),
    ("2500", "Loans Payable", LIABILITY),
    # Equity
    ("3000", "Owner's Capital", EQUITY),
    ("3100", "Owner's Draw", EQUITY),
    ("3900", "Retained Earnings", EQUITY),
    # Revenue
    ("4000", "Sales Revenue", REVENUE),
    ("4100", "Service Revenue", REVENUE),
    ("4900", "Other Income", REVENUE),
    # Cost of goods sold
    ("5000", "Cost of Goods Sold", EXPENSE),
    ("5100", "Materials & Supplies", EXPENSE),
    ("5200", "Subcontractors", EXPENSE),
    # Operating expenses
    ("6000", "Advertising & Marketing", EXPENSE),
    ("6050", "Bank & Merchant Fees", EXPENSE),
    ("6100", "Office Supplies", EXPENSE),
    ("6150", "Software & Subscriptions", EXPENSE),
    ("6200", "Rent & Lease", EXPENSE),
    ("6250", "Utilities", EXPENSE),
    ("6300", "Insurance", EXPENSE),
    ("6350", "Professional Fees", EXPENSE),
    ("6400", "Travel", EXPENSE),
    ("6450", "Meals & Entertainment", EXPENSE),
    ("6500", "Vehicle & Fuel", EXPENSE),
    ("6550", "Repairs & Maintenance", EXPENSE),
    ("6600", "Shipping & Postage", EXPENSE),
    ("6650", "Telephone & Internet", EXPENSE),
    ("6700", "Interest Expense", EXPENSE),
    ("6750", "Taxes & Licenses", EXPENSE),
    ("6900", "Uncategorized Expense", EXPENSE),
]

# Where a transaction lands when no rule matches. Deliberately a real account rather
# than NULL: the books stay balanced and complete, and the P&L shows an honest
# "Uncategorized" line the owner is motivated to clear. Hiding unknowns outside the
# ledger would be the dishonest option.
UNCATEGORIZED_EXPENSE_CODE = "6900"
UNCATEGORIZED_REVENUE_CODE = "4900"


def seed_default_chart(conn: sqlite3.Connection) -> None:
    conn.executemany(
        """INSERT INTO accounts (code, name, type, normal_balance)
           VALUES (?, ?, ?, ?)""",
        [(code, name, type_, NORMAL_BALANCE[type_]) for code, name, type_ in DEFAULT_CHART],
    )


def by_code(conn: sqlite3.Connection, code: str) -> Account:
    row = conn.execute(
        "SELECT id, code, name, type, normal_balance FROM accounts WHERE code = ?", (code,)
    ).fetchone()
    if row is None:
        raise KeyError(f"no account with code {code!r}")
    return Account(**dict(row))


def list_all(conn: sqlite3.Connection, *, active_only: bool = True) -> list[Account]:
    sql = "SELECT id, code, name, type, normal_balance FROM accounts"
    if active_only:
        sql += " WHERE is_active = 1"
    sql += " ORDER BY code"
    return [Account(**dict(row)) for row in conn.execute(sql)]


def create(
    conn: sqlite3.Connection, code: str, name: str, type_: str, description: str | None = None
) -> Account:
    if type_ not in NORMAL_BALANCE:
        raise ValueError(f"unknown account type {type_!r}")

    low, high = TYPE_RANGES[type_]
    if not code.isdigit() or not (low <= int(code) <= high):
        raise ValueError(
            f"account code {code!r} is outside the {low}-{high} range for {type_} accounts"
        )

    cursor = conn.execute(
        """INSERT INTO accounts (code, name, type, normal_balance, description)
           VALUES (?, ?, ?, ?, ?)""",
        (code, name, type_, NORMAL_BALANCE[type_], description),
    )
    return Account(
        id=cursor.lastrowid, code=code, name=name, type=type_,
        normal_balance=NORMAL_BALANCE[type_],
    )
