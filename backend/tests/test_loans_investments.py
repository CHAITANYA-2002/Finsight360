"""EMI mathematics, FOIR, refinancing, and portfolio analytics."""

from decimal import Decimal

import pytest

from app.services.loan_service import amortization_schedule, compute_emi


def test_emi_known_value():
    # ₹10,00,000 @ 8.5% for 240 months — standard calculators give ₹8,678
    emi = compute_emi(Decimal("1000000"), Decimal("8.5"), 240)
    assert Decimal("8677") <= emi <= Decimal("8679")


def test_emi_zero_rate_is_simple_division():
    assert compute_emi(Decimal("120000"), Decimal("0"), 12) == Decimal("10000.00")


def test_amortization_invariants():
    schedule = amortization_schedule(Decimal("500000"), Decimal("9.0"), 60, __import__("datetime").date(2026, 1, 5))
    assert len(schedule) == 60
    total_principal = sum(r.principal_component for r in schedule)
    assert total_principal == Decimal("500000.00")
    assert schedule[-1].outstanding == Decimal("0.00")
    # interest declines over time on reducing balance
    assert schedule[0].interest_component > schedule[-1].interest_component


@pytest.fixture(scope="module")
def loan(client, owner):
    resp = client.post(
        "/api/v1/loans",
        json={
            "name": "Car Loan",
            "loan_type": "car",
            "lender": "HDFC Bank",
            "principal": "800000",
            "annual_rate": "9.25",
            "tenure_months": 60,
            "start_date": "2025-06-01",
        },
        headers=owner["headers"],
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_loan_view_fields(loan):
    assert float(loan["emi"]) > 0
    assert 0 < float(loan["outstanding_principal"]) < 800000
    assert loan["months_elapsed"] >= 12


def test_affordability_verdicts(client, owner, loan):
    # small loan on 1.5L income -> comfortable
    resp = client.post(
        "/api/v1/loans/affordability",
        json={"monthly_income": "150000", "principal": "300000", "annual_rate": "10", "tenure_months": 48},
        headers=owner["headers"],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["verdict"] in ("comfortable", "stretched")
    assert body["explanation"]
    assert body["foir"] > 0

    # huge loan on small income -> unaffordable
    resp = client.post(
        "/api/v1/loans/affordability",
        json={"monthly_income": "40000", "principal": "5000000", "annual_rate": "9", "tenure_months": 120},
        headers=owner["headers"],
    )
    assert resp.json()["verdict"] == "unaffordable"


def test_refinance_simulation(client, owner, loan):
    resp = client.post(
        "/api/v1/loans/refinance",
        json={"loan_id": loan["id"], "new_annual_rate": "7.5", "processing_fee": "5000"},
        headers=owner["headers"],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert float(body["new_emi"]) < float(body["current_emi"])
    assert body["explanation"]


def test_loan_creation_triggers_health_recalc(client, owner):
    audit = client.get("/api/v1/audit", headers=owner["headers"]).json()
    triggers = [a["meta"].get("trigger") for a in audit if a["action"] == "health.recalculated"]
    assert "loan.created" in triggers


@pytest.fixture(scope="module")
def portfolio(client, owner):
    resp = client.post(
        "/api/v1/investments/portfolios", json={"name": "Core"}, headers=owner["headers"]
    )
    assert resp.status_code == 201
    pid = resp.json()["id"]
    for holding in [
        {"symbol": "RELIANCE", "asset_class": "equity", "sector": "Energy",
         "quantity": "50", "avg_buy_price": "2400", "current_price": "2900"},
        {"symbol": "INFY", "asset_class": "equity", "sector": "IT",
         "quantity": "100", "avg_buy_price": "1500", "current_price": "1450"},
        {"symbol": "GOLDBEES", "asset_class": "gold", "sector": "Commodity",
         "quantity": "500", "avg_buy_price": "55", "current_price": "62"},
    ]:
        r = client.post(
            f"/api/v1/investments/portfolios/{pid}/holdings", json=holding, headers=owner["headers"]
        )
        assert r.status_code == 201
    return pid


def test_investment_overview(client, owner, portfolio):
    resp = client.get("/api/v1/investments/overview", headers=owner["headers"])
    assert resp.status_code == 200
    body = resp.json()
    # 50*2900 + 100*1450 + 500*62 = 321000
    assert float(body["current_value"]) == 321000.00
    assert 0 < body["diversification_score"] <= 100
    classes = {s["label"] for s in body["allocation_by_class"]}
    assert classes == {"equity", "gold"}


def test_risk_metrics_honest_without_history(client, owner, portfolio):
    resp = client.get("/api/v1/investments/risk", headers=owner["headers"])
    assert resp.status_code == 200
    body = resp.json()
    # no seeded price history in this test DB: metrics must be null, not fabricated
    assert body["sharpe_ratio"] is None
    assert "price history" in body["data_note"] or "overlapping" in body["data_note"]


def test_rebalance_suggestions_explain(client, owner, portfolio):
    resp = client.get("/api/v1/investments/rebalance", headers=owner["headers"])
    assert resp.status_code == 200
    suggestions = resp.json()
    assert suggestions
    assert all(s["explanation"] for s in suggestions)
