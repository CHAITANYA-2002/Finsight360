"""Invoice lifecycle state machine, payments, and the connected event chain."""

import pytest


@pytest.fixture(scope="module")
def client_id(client, owner):
    resp = client.post(
        "/api/v1/clients",
        json={"name": "Acme Corp", "email": "billing@acme.in", "gstin": "29ABCDE1234F1Z5"},
        headers=owner["headers"],
    )
    assert resp.status_code == 201
    return resp.json()["id"]


@pytest.fixture(scope="module")
def invoice(client, owner, client_id):
    resp = client.post(
        "/api/v1/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-06-01",
            "due_date": "2026-07-01",
            "items": [
                {"description": "Consulting — May", "quantity": "10", "unit_price": "5000", "tax_rate": "18"},
                {"description": "Deployment support", "quantity": "1", "unit_price": "15000", "tax_rate": "18"},
            ],
        },
        headers=owner["headers"],
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_invoice_totals_gst_math(invoice):
    assert float(invoice["subtotal"]) == 65000.00
    assert float(invoice["tax_amount"]) == 11700.00
    assert float(invoice["total"]) == 76700.00
    assert invoice["status"] == "draft"
    assert invoice["invoice_number"].startswith("INV-2026-")


def test_duplicate_client_name_rejected(client, owner, client_id):
    resp = client.post(
        "/api/v1/clients", json={"name": "Acme Corp"}, headers=owner["headers"]
    )
    assert resp.status_code == 409


def test_payment_on_draft_rejected(client, owner, invoice):
    resp = client.post(
        f"/api/v1/invoices/{invoice['id']}/payments",
        json={"amount": "100", "paid_at": "2026-06-10"},
        headers=owner["headers"],
    )
    assert resp.status_code == 409


def test_send_then_partial_payment(client, owner, invoice):
    sent = client.post(f"/api/v1/invoices/{invoice['id']}/send", headers=owner["headers"])
    assert sent.status_code == 200
    assert sent.json()["status"] == "sent"

    paid = client.post(
        f"/api/v1/invoices/{invoice['id']}/payments",
        json={"amount": "40000", "paid_at": "2026-06-15", "method": "upi"},
        headers=owner["headers"],
    )
    assert paid.status_code == 200
    assert paid.json()["status"] == "partially_paid"
    assert float(paid.json()["amount_paid"]) == 40000.00


def test_edit_after_send_rejected(client, owner, invoice, client_id):
    resp = client.put(
        f"/api/v1/invoices/{invoice['id']}",
        json={
            "client_id": client_id,
            "issue_date": "2026-06-01",
            "due_date": "2026-07-01",
            "items": [{"description": "tampered", "quantity": "1", "unit_price": "1"}],
        },
        headers=owner["headers"],
    )
    assert resp.status_code == 409


def test_overpayment_rejected(client, owner, invoice):
    resp = client.post(
        f"/api/v1/invoices/{invoice['id']}/payments",
        json={"amount": "50000", "paid_at": "2026-06-20"},
        headers=owner["headers"],
    )
    assert resp.status_code == 422
    assert "exceeds balance" in resp.json()["detail"]


def test_cancel_after_payment_rejected(client, owner, invoice):
    resp = client.post(f"/api/v1/invoices/{invoice['id']}/cancel", headers=owner["headers"])
    assert resp.status_code == 409


def test_full_payment_completes_lifecycle_and_fires_events(client, owner, invoice):
    resp = client.post(
        f"/api/v1/invoices/{invoice['id']}/payments",
        json={"amount": "36700", "paid_at": "2026-06-25", "method": "bank_transfer"},
        headers=owner["headers"],
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "paid"

    # connected events: notification + audit trail + health recalc
    notifications = client.get("/api/v1/notifications", headers=owner["headers"]).json()
    assert any("fully paid" in n["title"] for n in notifications)

    audit = client.get("/api/v1/audit", headers=owner["headers"]).json()
    actions = {a["action"] for a in audit}
    assert "invoice.payment_recorded" in actions
    assert "health.recalculated" in actions

    history = client.get("/api/v1/health-score/history", headers=owner["headers"]).json()
    assert len(history) >= 2  # recalculated more than once by now


def test_paid_invoice_is_immutable(client, owner, invoice, client_id):
    resp = client.put(
        f"/api/v1/invoices/{invoice['id']}",
        json={
            "client_id": client_id,
            "issue_date": "2026-06-01",
            "due_date": "2026-07-01",
            "items": [{"description": "tamper", "quantity": "1", "unit_price": "1"}],
        },
        headers=owner["headers"],
    )
    assert resp.status_code == 409


def test_tenant_isolation_on_invoices(client, other_tenant, invoice):
    resp = client.get(f"/api/v1/invoices/{invoice['id']}", headers=other_tenant["headers"])
    assert resp.status_code == 404  # not 403: existence is not leaked


def test_invoice_numbers_are_sequential(client, owner, client_id):
    resp = client.post(
        "/api/v1/invoices",
        json={
            "client_id": client_id,
            "issue_date": "2026-06-02",
            "due_date": "2026-07-02",
            "items": [{"description": "Retainer", "quantity": "1", "unit_price": "20000"}],
        },
        headers=owner["headers"],
    )
    assert resp.status_code == 201
    assert resp.json()["invoice_number"] == "INV-2026-0002"
