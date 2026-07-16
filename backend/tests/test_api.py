"""API tests.

These exercise the real HTTP stack. That matters more than it sounds: FastAPI runs
sync endpoints in a worker threadpool, and the first version of db.connect() worked
perfectly in every unit test and fell over on the first real request
(sqlite3.ProgrammingError: objects created in a thread can only be used in that same
thread). Only a test that goes through the actual app catches that class of bug.
"""

from __future__ import annotations

import threading

import pytest
from fastapi.testclient import TestClient

from slowbooks import deps
from slowbooks.main import app

CHASE = """Transaction Date,Post Date,Description,Category,Type,Amount
01/15/2026,01/16/2026,STAPLES 00123 SEATTLE WA,Shopping,Sale,-450.00
01/22/2026,01/23/2026,STRIPE TRANSFER,Income,Deposit,2500.00
01/28/2026,01/29/2026,ZZQQ MYSTERY VENDOR,Other,Sale,-99.00
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SLOWBOOKS_DB", str(tmp_path / "test.db"))
    deps.reset_connection()
    yield TestClient(app)
    deps.reset_connection()


@pytest.fixture
def checking_id(client):
    accounts = client.get("/api/accounts").json()
    return next(a for a in accounts if a["code"] == "1000")["id"]


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "ledger_balanced": True}


def test_concurrent_first_requests_do_not_race_on_connection_setup(tmp_path, monkeypatch):
    """Regression: the frontend's opening Promise.all([health, accounts]) hit a
    cold backend with two simultaneous requests. Both threads found the connection
    cache empty and each built one, and the loser died on
    `PRAGMA journal_mode = WAL` with 'database is locked'.

    Caught by loading the actual page, not by any unit test -- concurrency bugs need
    concurrency to show up.
    """
    monkeypatch.setenv("SLOWBOOKS_DB", str(tmp_path / "race.db"))
    deps.reset_connection()

    client = TestClient(app)
    results: list[int] = []
    errors: list[Exception] = []

    def hammer(path: str) -> None:
        try:
            results.append(client.get(path).status_code)
        except Exception as exc:
            errors.append(exc)

    # Fire concurrently at a cold cache, which is the exact shape of the real failure.
    threads = [
        threading.Thread(target=hammer, args=(path,))
        for path in ["/api/health", "/api/accounts"] * 4
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    deps.reset_connection()
    assert not errors, f"concurrent requests raised: {errors}"
    assert results == [200] * 8


def test_default_chart_is_seeded(client):
    accounts = client.get("/api/accounts").json()
    assert len(accounts) > 30
    assert {a["type"] for a in accounts} == {
        "asset", "liability", "equity", "revenue", "expense"
    }


def test_new_account_must_fit_its_type_range(client):
    ok = client.post("/api/accounts", json={"code": "6800", "name": "Dues", "type": "expense"})
    assert ok.status_code == 201

    # 1200 is an asset code; asking for an expense there is a mistake worth blocking.
    bad = client.post("/api/accounts", json={"code": "1200", "name": "Nope", "type": "expense"})
    assert bad.status_code == 400
    assert "range" in bad.json()["detail"]


def test_full_import_to_report_flow(client, checking_id):
    upload = client.post(
        f"/api/imports?account_id={checking_id}",
        files={"file": ("chase.csv", CHASE, "text/csv")},
    )
    assert upload.status_code == 200
    summary = upload.json()
    assert summary["rows_read"] == 3
    assert summary["auto_categorized"] == 2
    assert summary["needs_review"] == 1

    staged = client.get(f"/api/imports/{summary['batch_id']}/transactions").json()
    assert len(staged) == 3
    # Principle 8: every suggestion explains itself.
    assert all(row["reason"] for row in staged if row["suggested_account_id"])

    posted = client.post(f"/api/imports/{summary['batch_id']}/post").json()
    assert posted == {"posted": 2, "still_pending": 1}

    pnl = client.get("/api/reports/profit-and-loss?start=2026-01-01&end=2026-12-31").json()
    assert pnl["revenue"]["total_minor"] == 250000
    assert pnl["net_income_minor"] == 205000

    sheet = client.get("/api/reports/balance-sheet?as_of=2026-12-31").json()
    assert sheet["balanced"]

    trial = client.get("/api/reports/trial-balance?as_of=2026-12-31").json()
    assert trial["balanced"]


def test_bad_csv_returns_400_not_500(client, checking_id):
    response = client.post(
        f"/api/imports?account_id={checking_id}",
        files={"file": ("junk.csv", "some,random,columns\n1,2,3\n", "text/csv")},
    )
    assert response.status_code == 400
    assert "date column" in response.json()["detail"]


def test_pnl_rejects_backwards_period(client):
    response = client.get("/api/reports/profit-and-loss?start=2026-12-31&end=2026-01-01")
    assert response.status_code == 400


def test_void_via_api(client, checking_id):
    upload = client.post(
        f"/api/imports?account_id={checking_id}",
        files={"file": ("chase.csv", CHASE, "text/csv")},
    )
    batch_id = upload.json()["batch_id"]
    staged = client.get(f"/api/imports/{batch_id}/transactions").json()
    target = next(row for row in staged if row["suggested_account_id"])

    entry_id = client.post(f"/api/staged/{target['id']}/post", json={}).json()["entry_id"]

    voided = client.post(f"/api/entries/{entry_id}/void", json={"reason": "personal"})
    assert voided.status_code == 200
    assert voided.json()["reversing_entry_id"] != entry_id

    # Voiding twice is a user error, not a server error.
    again = client.post(f"/api/entries/{entry_id}/void", json={})
    assert again.status_code == 400
    assert client.get("/api/health").json()["ledger_balanced"]


def test_user_rule_created_via_api_is_applied_on_import(client, checking_id):
    accounts = client.get("/api/accounts").json()
    meals = next(a for a in accounts if a["code"] == "6450")["id"]

    created = client.post(
        "/api/rules", json={"pattern": "ZZQQ MYSTERY", "account_id": meals}
    )
    assert created.status_code == 201

    # The rule the user just wrote should pick up the row that needed review.
    upload = client.post(
        f"/api/imports?account_id={checking_id}",
        files={"file": ("chase.csv", CHASE, "text/csv")},
    )
    assert upload.json()["needs_review"] == 0


def test_invalid_regex_rule_returns_400(client, checking_id):
    response = client.post(
        "/api/rules",
        json={"pattern": "[unclosed", "account_id": 1, "match_type": "regex"},
    )
    assert response.status_code == 400
