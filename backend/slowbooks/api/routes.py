"""HTTP API.

Thin by design: shape, validate, serialize. No accounting rules live here -- they
belong to the domain modules (see docs/engineering/architecture.md).
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, Field

from slowbooks import accounts, categorize, ledger, posting, reports, settings, transfers
from slowbooks.deps import get_db
from slowbooks.importing import csv_import

router = APIRouter()


# ---------------------------------------------------------------- accounts


class AccountIn(BaseModel):
    code: str = Field(..., pattern=r"^\d{4}$")
    name: str = Field(..., min_length=1)
    type: str
    description: str | None = None
    is_statement_account: bool = False


@router.get("/accounts", tags=["accounts"])
def list_accounts(conn=Depends(get_db)):
    return [
        {"id": a.id, "code": a.code, "name": a.name, "type": a.type,
         "normal_balance": a.normal_balance,
         # Drives both the import target list and the transfer targets, replacing the
         # frontend's old code-prefix guess (ADR 0007).
         "is_statement_account": a.is_statement_account}
        for a in accounts.list_all(conn)
    ]


@router.post("/accounts", tags=["accounts"], status_code=201)
def create_account(payload: AccountIn, conn=Depends(get_db)):
    try:
        account = accounts.create(
            conn, payload.code, payload.name, payload.type, payload.description,
            is_statement_account=payload.is_statement_account,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"id": account.id, "code": account.code, "name": account.name,
            "type": account.type}


# ---------------------------------------------------------------- import


@router.post("/imports", tags=["import"])
async def import_statement(account_id: int, file: UploadFile, conn=Depends(get_db)):
    """Stage a CSV against an account.

    Staged, not posted: the user previews and confirms before anything reaches the
    ledger (principle 8).
    """
    raw = await file.read()
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Bank exports are frequently Windows-1252, and it never fails to decode --
        # so it is the right last resort rather than a first guess.
        content = raw.decode("cp1252", errors="replace")

    try:
        return csv_import.import_csv(
            conn, content, file.filename or "upload.csv", account_id
        )
    except csv_import.ImportError_ as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/imports/{batch_id}/transactions", tags=["import"])
def list_staged(batch_id: int, conn=Depends(get_db)):
    from slowbooks import money

    rows = conn.execute(
        """SELECT s.id, s.txn_date, s.description, s.amount_minor, s.status,
                  s.account_id, s.suggested_account_id, s.suggested_reason,
                  s.suggested_rule_id, s.transfer_match_id,
                  a.code AS suggested_code, a.name AS suggested_name,
                  r.is_builtin AS rule_is_builtin,
                  m.description AS match_description, m.txn_date AS match_date,
                  ma.code AS match_account_code, ma.name AS match_account_name
             FROM staged_transactions s
             LEFT JOIN accounts a ON a.id = s.suggested_account_id
             LEFT JOIN rules r    ON r.id = s.suggested_rule_id
             LEFT JOIN staged_transactions m ON m.id = s.transfer_match_id
             LEFT JOIN accounts ma ON ma.id = m.account_id
            WHERE s.batch_id = ?
            ORDER BY s.txn_date, s.id""",
        (batch_id,),
    ).fetchall()

    return [
        {
            "id": r["id"],
            "date": r["txn_date"],
            "description": r["description"],
            "amount_minor": r["amount_minor"],
            "amount": money.format(r["amount_minor"]),
            "status": r["status"],
            # The statement this row came from. The UI needs it to avoid offering
            # "transfer to" the very account the money is already in -- an option that
            # could only ever produce an error.
            "account_id": r["account_id"],
            "suggested_account_id": r["suggested_account_id"],
            "suggested_account": (
                f'{r["suggested_code"]} {r["suggested_name"]}' if r["suggested_code"] else None
            ),
            "reason": r["suggested_reason"],
            "rule_id": r["suggested_rule_id"],
            # ADR 0006: a shipped guess and a rule the user wrote carry very different
            # weight, and collapsing them is what lets a bad guess pass unexamined.
            "is_starter_rule": bool(r["rule_is_builtin"]),
            # ADR 0007: a transfer is not a category, so the UI must not offer one.
            "is_transfer": r["transfer_match_id"] is not None,
            "transfer_match_id": r["transfer_match_id"],
            "transfer_counterpart": (
                {
                    "account": f'{r["match_account_code"]} {r["match_account_name"]}',
                    "date": r["match_date"],
                    "description": r["match_description"],
                }
                if r["transfer_match_id"] is not None and r["match_account_code"]
                else None
            ),
        }
        for r in rows
    ]


@router.delete("/staged/{staged_id}/transfer-match", tags=["import"], status_code=204)
def unlink_transfer(staged_id: int, conn=Depends(get_db)):
    """Reject a suggested transfer pairing (ADR 0007).

    Detection is a suggestion, not a verdict: two unrelated $500 movements in the same
    week look exactly like a transfer, and the user is the one who knows.
    """
    transfers.unlink(conn, staged_id)


class PostStagedIn(BaseModel):
    account_id: int | None = None


@router.post("/staged/{staged_id}/post", tags=["import"])
def post_staged_transaction(staged_id: int, payload: PostStagedIn, conn=Depends(get_db)):
    try:
        entry_id = posting.post_staged(conn, staged_id, payload.account_id)
    except (posting.PostingError, ledger.LedgerError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"entry_id": entry_id}


@router.post("/imports/{batch_id}/post", tags=["import"])
def post_batch(batch_id: int, conn=Depends(get_db)):
    try:
        return posting.post_batch(conn, batch_id)
    except (posting.PostingError, ledger.LedgerError) as exc:
        raise HTTPException(400, str(exc)) from exc


# ---------------------------------------------------------------- rules


class RuleIn(BaseModel):
    pattern: str = Field(..., min_length=1)
    account_id: int
    match_type: str = "contains"
    applies_to: str = "any"
    priority: int = categorize.rules.DEFAULT_PRIORITY


@router.get("/rules", tags=["rules"])
def list_rules(conn=Depends(get_db)):
    rows = conn.execute(
        """SELECT r.id, r.priority, r.match_type, r.pattern, r.applies_to, r.is_builtin,
                  a.code AS account_code, a.name AS account_name
             FROM rules r JOIN accounts a ON a.id = r.account_id
            ORDER BY r.priority, r.id"""
    ).fetchall()
    return [dict(row) for row in rows]


@router.post("/rules", tags=["rules"], status_code=201)
def create_rule(payload: RuleIn, conn=Depends(get_db)):
    try:
        rule_id = categorize.create_rule(
            conn, payload.pattern, payload.account_id,
            match_type=payload.match_type, applies_to=payload.applies_to,
            priority=payload.priority,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"id": rule_id}


@router.delete("/rules/{rule_id}", tags=["rules"], status_code=204)
def delete_rule(rule_id: int, conn=Depends(get_db)):
    conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))


# ---------------------------------------------------------------- ledger


class VoidIn(BaseModel):
    reason: str | None = None


@router.post("/entries/{entry_id}/void", tags=["ledger"])
def void_entry(entry_id: int, payload: VoidIn, conn=Depends(get_db)):
    """Void by reversal. Nothing is ever deleted (ADR 0004)."""
    try:
        reversal_id = ledger.void(conn, entry_id, payload.reason)
    except ledger.LedgerError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"reversing_entry_id": reversal_id}


# ---------------------------------------------------------------- reports


@router.get("/reports/profit-and-loss", tags=["reports"])
def get_pnl(start: date, end: date, conn=Depends(get_db)):
    if start > end:
        raise HTTPException(400, "start date must not be after end date")
    return reports.profit_and_loss(conn, start, end)


@router.get("/reports/balance-sheet", tags=["reports"])
def get_balance_sheet(as_of: date, conn=Depends(get_db)):
    return reports.balance_sheet(conn, as_of)


@router.get("/reports/trial-balance", tags=["reports"])
def get_trial_balance(as_of: date, conn=Depends(get_db)):
    return reports.trial_balance(conn, as_of)


# ---------------------------------------------------------------- settings


@router.get("/settings/starter-rules-acknowledged", tags=["settings"])
def get_starter_rules_ack(conn=Depends(get_db)):
    return {
        "acknowledged": settings.get_bool(conn, settings.STARTER_RULES_ACKNOWLEDGED)
    }


@router.post("/settings/starter-rules-acknowledged", tags=["settings"])
def acknowledge_starter_rules(conn=Depends(get_db)):
    """Record that the user has seen the first-run starter-rule warning (ADR 0006).

    Stored in the book file, not the browser: acknowledgement should travel with the
    books when the user copies them to another machine.
    """
    settings.set_bool(conn, settings.STARTER_RULES_ACKNOWLEDGED, True)
    return {"acknowledged": True}


@router.get("/health", tags=["system"])
def health(conn=Depends(get_db)):
    return {"status": "ok", "ledger_balanced": ledger.is_balanced(conn)}
