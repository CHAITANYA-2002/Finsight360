"""CSV import, duplicate prevention, categorization, budgets, analytics."""

import io

HDFC_CSV = """Date,Narration,Chq./Ref.No.,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance
01/03/2026,UPI-SWIGGY-9876@ybl-AXIS BANK,REF001,01/03/2026,450.00,,99550.00
02/03/2026,UPI-BIGBASKET-1234@ok-HDFC,REF002,02/03/2026,"2,150.00",,97400.00
05/03/2026,NEFT-N123456-ACME CORP SALARY-MAR,REF003,05/03/2026,,"1,50,000.00",247400.00
07/03/2026,POS 411111 AMAZON RETAIL,REF004,07/03/2026,3200.00,,244200.00
10/03/2026,UPI-NETFLIX-AUTOPAY@icici,REF005,10/03/2026,649.00,,243551.00
"""

GENERIC_CSV = """Date,Description,Amount,Type
2026-03-15,Uber trip to airport,850.00,debit
2026-03-16,Client payment invoice,25000.00,credit
01/03/2026,UPI-SWIGGY-9876@ybl-AXIS BANK,450.00,debit
"""


def _upload(client, headers, name, body):
    return client.post(
        "/api/v1/transactions/import",
        files={"file": (name, io.BytesIO(body.encode()), "text/csv")},
        headers=headers,
    )


def test_hdfc_import_and_categorization(client, owner):
    resp = _upload(client, owner["headers"], "hdfc_march.csv", HDFC_CSV)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["bank_format"] == "hdfc"
    assert body["imported_count"] == 5
    assert body["duplicate_count"] == 0

    txns = client.get("/api/v1/transactions", headers=owner["headers"]).json()
    by_merchant = {t["merchant"]: t for t in txns["items"]}
    assert "Swiggy" in by_merchant
    assert by_merchant["Swiggy"]["category"] == "food_dining"
    assert by_merchant["Swiggy"]["txn_type"] == "debit"
    # lakh-formatted deposit parsed correctly
    salary = [t for t in txns["items"] if t["txn_type"] == "credit"]
    assert any(float(t["amount"]) == 150000.00 for t in salary)


def test_same_file_reimport_blocked(client, owner):
    resp = _upload(client, owner["headers"], "hdfc_march_again.csv", HDFC_CSV)
    assert resp.status_code == 409
    assert "already imported" in resp.json()["detail"]


def test_overlapping_rows_deduplicated(client, owner):
    # third row of GENERIC_CSV duplicates an HDFC row (same date/desc/amount/type)
    resp = _upload(client, owner["headers"], "generic.csv", GENERIC_CSV)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["bank_format"] == "generic"
    assert body["imported_count"] == 2
    assert body["duplicate_count"] == 1


def test_unknown_format_rejected(client, owner):
    resp = _upload(client, owner["headers"], "junk.csv", "foo,bar\n1,2\n")
    assert resp.status_code == 422


def test_import_triggers_event_chain(client, owner):
    """transactions.imported -> health recalculated + notification created."""
    health = client.get("/api/v1/health-score", headers=owner["headers"]).json()
    assert 0 <= health["score"] <= 100
    assert len(health["components"]) == 8

    notifications = client.get("/api/v1/notifications", headers=owner["headers"]).json()
    assert any("imported" in n["title"] for n in notifications)


def test_recategorize_marks_user_source(client, owner):
    txns = client.get("/api/v1/transactions", headers=owner["headers"]).json()["items"]
    target = txns[0]
    resp = client.patch(
        f"/api/v1/transactions/{target['id']}",
        json={"category": "entertainment"},
        headers=owner["headers"],
    )
    assert resp.status_code == 200
    assert resp.json()["category"] == "entertainment"
    assert resp.json()["category_source"] == "user"


def test_budget_status_tracks_spend(client, owner):
    resp = client.put(
        "/api/v1/budgets",
        json={"category": "groceries", "monthly_limit": "10000"},
        headers=owner["headers"],
    )
    assert resp.status_code == 201
    status = resp.json()
    assert status["category"] == "groceries"
    assert float(status["monthly_limit"]) == 10000.0


def test_cashflow_analytics(client, owner):
    points = client.get("/api/v1/transactions/cashflow", headers=owner["headers"]).json()
    assert points, "cashflow should have at least one month"
    march = next(p for p in points if p["month"] == "2026-03")
    assert float(march["inflow"]) == 175000.00  # salary + client payment
