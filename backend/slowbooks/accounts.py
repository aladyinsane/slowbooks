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
    # True for accounts you can import a statement for and transfer between (ADR 0007).
    is_statement_account: bool = False


# The accounts money actually moves *through*, as opposed to the categories it moves
# *to*. Note this is not "all assets and liabilities": Accounts Receivable and Equipment
# are assets you cannot transfer to, and offering them as transfer targets would be
# offering nonsense. A loan is here because paying it down is a real transfer of money.
STATEMENT_ACCOUNT_CODES = frozenset({
    "1000",  # Business Checking
    "1010",  # Business Savings
    "2100",  # Credit Card Payable
    "2500",  # Loans Payable
})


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


_SELECT = "SELECT id, code, name, type, normal_balance, is_statement_account FROM accounts"


def _to_account(row: sqlite3.Row) -> Account:
    data = dict(row)
    data["is_statement_account"] = bool(data["is_statement_account"])
    return Account(**data)


def seed_default_chart(conn: sqlite3.Connection) -> None:
    conn.executemany(
        """INSERT INTO accounts (code, name, type, normal_balance, is_statement_account)
           VALUES (?, ?, ?, ?, ?)""",
        [
            (code, name, type_, NORMAL_BALANCE[type_], int(code in STATEMENT_ACCOUNT_CODES))
            for code, name, type_ in DEFAULT_CHART
        ],
    )


def by_code(conn: sqlite3.Connection, code: str) -> Account:
    row = conn.execute(f"{_SELECT} WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise KeyError(f"no account with code {code!r}")
    return _to_account(row)


def list_all(conn: sqlite3.Connection, *, active_only: bool = True) -> list[Account]:
    sql = _SELECT
    if active_only:
        sql += " WHERE is_active = 1"
    sql += " ORDER BY code"
    return [_to_account(row) for row in conn.execute(sql)]


def list_statement_accounts(conn: sqlite3.Connection) -> list[Account]:
    """Accounts you can import a statement for, and transfer between (ADR 0007)."""
    return [
        _to_account(row)
        for row in conn.execute(
            f"{_SELECT} WHERE is_statement_account = 1 AND is_active = 1 ORDER BY code"
        )
    ]


def is_statement_account(conn: sqlite3.Connection, account_id: int) -> bool:
    row = conn.execute(
        "SELECT is_statement_account FROM accounts WHERE id = ?", (account_id,)
    ).fetchone()
    return bool(row and row["is_statement_account"])


def create(
    conn: sqlite3.Connection,
    code: str,
    name: str,
    type_: str,
    description: str | None = None,
    *,
    is_statement_account: bool = False,
) -> Account:
    if type_ not in NORMAL_BALANCE:
        raise ValueError(f"unknown account type {type_!r}")

    low, high = TYPE_RANGES[type_]
    if not code.isdigit() or not (low <= int(code) <= high):
        raise ValueError(
            f"account code {code!r} is outside the {low}-{high} range for {type_} accounts"
        )
    if is_statement_account and type_ not in (ASSET, LIABILITY):
        # You cannot hold money in an expense account. Catching this here keeps a
        # nonsensical transfer target out of the UI rather than out of a bug report.
        raise ValueError("only asset or liability accounts can be statement accounts")

    cursor = conn.execute(
        """INSERT INTO accounts (code, name, type, normal_balance, description,
                                 is_statement_account)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (code, name, type_, NORMAL_BALANCE[type_], description, int(is_statement_account)),
    )
    return Account(
        id=cursor.lastrowid, code=code, name=name, type=type_,
        normal_balance=NORMAL_BALANCE[type_], is_statement_account=is_statement_account,
    )
