"""Self-tracker features: manual transaction CRUD, CSV export, savings goals.

These cover the persona that tracks expenses by hand rather than importing
bank CSVs — the workflows that were missing from V1.
"""

from datetime import date, timedelta


# --- manual transactions ---------------------------------------------------

def test_manual_add_expense_autocategorizes(client, owner):
    resp = client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-02", "description": "UPI-SWIGGY-ORDER@ybl", "amount": "420", "txn_type": "debit"},
        headers=owner["headers"],
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["merchant"] == "Swiggy"
    assert body["category"] == "food_dining"
    assert body["txn_type"] == "debit"


def test_manual_add_with_explicit_category(client, owner):
    resp = client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-02", "description": "Chai at the tapri", "amount": "20",
              "txn_type": "debit", "category": "food_dining"},
        headers=owner["headers"],
    )
    assert resp.status_code == 201
    assert resp.json()["category_source"] == "user"


def test_manual_add_income_and_cashflow(client, owner):
    resp = client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-01", "description": "Freelance payment", "amount": "50000",
              "txn_type": "credit", "category": "business_income"},
        headers=owner["headers"],
    )
    assert resp.status_code == 201
    cashflow = client.get("/api/v1/transactions/cashflow", headers=owner["headers"]).json()
    july = next((p for p in cashflow if p["month"] == "2026-07"), None)
    assert july is not None
    assert float(july["inflow"]) >= 50000.00


def test_two_identical_manual_entries_both_kept(client, owner):
    """Two ₹200 chais on the same day must NOT be deduped against each other."""
    payload = {"txn_date": "2026-07-03", "description": "Chai", "amount": "200", "txn_type": "debit"}
    first = client.post("/api/v1/transactions", json=payload, headers=owner["headers"])
    second = client.post("/api/v1/transactions", json=payload, headers=owner["headers"])
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


def test_edit_transaction(client, owner):
    created = client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-04", "description": "Groceries", "amount": "1500", "txn_type": "debit"},
        headers=owner["headers"],
    ).json()
    resp = client.put(
        f"/api/v1/transactions/{created['id']}",
        json={"amount": "1750", "description": "Groceries + household"},
        headers=owner["headers"],
    )
    assert resp.status_code == 200
    assert float(resp.json()["amount"]) == 1750.00
    assert resp.json()["description"] == "Groceries + household"


def test_delete_transaction(client, owner):
    created = client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-04", "description": "Mistaken entry", "amount": "999", "txn_type": "debit"},
        headers=owner["headers"],
    ).json()
    resp = client.delete(f"/api/v1/transactions/{created['id']}", headers=owner["headers"])
    assert resp.status_code == 204
    listing = client.get("/api/v1/transactions", params={"search": "Mistaken entry"}, headers=owner["headers"]).json()
    assert listing["total"] == 0


def test_manual_change_refreshes_health(client, owner):
    """A manual entry fires the same event chain as an import: the create is
    audited and a health recalculation follows."""
    before = len(client.get("/api/v1/health-score/history", headers=owner["headers"]).json())
    client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-05", "description": "Rent", "amount": "30000", "txn_type": "debit"},
        headers=owner["headers"],
    )
    actions = {a["action"] for a in client.get("/api/v1/audit", headers=owner["headers"]).json()}
    assert "transaction.created" in actions
    assert "health.recalculated" in actions
    after = len(client.get("/api/v1/health-score/history", headers=owner["headers"]).json())
    assert after > before  # a fresh health snapshot was persisted


def test_export_csv(client, owner):
    resp = client.get("/api/v1/transactions/export", headers=owner["headers"])
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "attachment" in resp.headers["content-disposition"]
    lines = resp.text.strip().splitlines()
    assert lines[0].startswith("Date,Description,Merchant,Category,Type,Amount")
    assert len(lines) > 1


def test_edit_other_tenant_transaction_404(client, owner, other_tenant):
    created = client.post(
        "/api/v1/transactions",
        json={"txn_date": "2026-07-04", "description": "Private", "amount": "100", "txn_type": "debit"},
        headers=owner["headers"],
    ).json()
    resp = client.put(
        f"/api/v1/transactions/{created['id']}",
        json={"amount": "1"},
        headers=other_tenant["headers"],
    )
    assert resp.status_code == 404


# --- savings goals ---------------------------------------------------------

def test_goal_lifecycle_and_progress(client, owner):
    target_date = (date.today() + timedelta(days=300)).isoformat()
    goal = client.post(
        "/api/v1/goals",
        json={"name": "Goa trip", "category": "travel", "target_amount": "60000", "target_date": target_date},
        headers=owner["headers"],
    )
    assert goal.status_code == 201, goal.text
    body = goal.json()
    assert float(body["saved_amount"]) == 0.0
    assert body["progress_pct"] == 0.0
    assert body["status"] == "active"

    gid = body["id"]
    contrib = client.post(
        f"/api/v1/goals/{gid}/contributions",
        json={"amount": "15000", "note": "first deposit"},
        headers=owner["headers"],
    )
    assert contrib.status_code == 200
    assert float(contrib.json()["saved_amount"]) == 15000.00
    assert contrib.json()["progress_pct"] == 25.0
    assert contrib.json()["monthly_needed"] is not None


def test_goal_achieved_notifies(client, owner):
    goal = client.post(
        "/api/v1/goals",
        json={"name": "New phone", "category": "gadget", "target_amount": "30000"},
        headers=owner["headers"],
    ).json()
    resp = client.post(
        f"/api/v1/goals/{goal['id']}/contributions",
        json={"amount": "30000"},
        headers=owner["headers"],
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "achieved"
    assert resp.json()["progress_pct"] == 100.0
    notifications = client.get("/api/v1/notifications", headers=owner["headers"]).json()
    assert any("Goal achieved" in n["title"] for n in notifications)


def test_goal_past_target_date_rejected(client, owner):
    resp = client.post(
        "/api/v1/goals",
        json={"name": "Too late", "target_amount": "1000", "target_date": "2020-01-01"},
        headers=owner["headers"],
    )
    assert resp.status_code == 422


def test_goal_delete(client, owner):
    goal = client.post(
        "/api/v1/goals", json={"name": "Temp goal", "target_amount": "5000"}, headers=owner["headers"]
    ).json()
    assert client.delete(f"/api/v1/goals/{goal['id']}", headers=owner["headers"]).status_code == 204


def test_goals_tenant_isolated(client, owner, other_tenant):
    client.post("/api/v1/goals", json={"name": "Mine", "target_amount": "1000"}, headers=owner["headers"])
    others = client.get("/api/v1/goals", headers=other_tenant["headers"]).json()
    assert all(g["name"] != "Mine" for g in others)


def test_viewer_cannot_create_goal(client, viewer):
    resp = client.post("/api/v1/goals", json={"name": "X", "target_amount": "1000"}, headers=viewer["headers"])
    assert resp.status_code == 403
