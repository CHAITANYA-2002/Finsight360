"""Dashboard, health engine, insights, search, audit access control."""


def test_dashboard_payload_shape(client, owner):
    resp = client.get("/api/v1/dashboard", headers=owner["headers"])
    assert resp.status_code == 200
    body = resp.json()
    for key in (
        "net_worth", "health_score", "cashflow_last_6m", "upcoming",
        "receivables_outstanding", "portfolio_value", "total_debt",
        "recent_activity", "active_insights",
    ):
        assert key in body
    assert isinstance(body["recent_activity"], list)


def test_health_components_sum_to_score(client, owner):
    resp = client.post("/api/v1/health-score/recompute", headers=owner["headers"])
    body = resp.json()
    assert len(body["components"]) == 8
    weighted = sum(c["score"] * c["weight"] for c in body["components"].values())
    assert abs(weighted - body["score"]) < 0.05
    assert body["grade"] in ("A+", "A", "B+", "B", "C", "D")
    assert all(c["detail"] for c in body["components"].values())


def test_insights_have_explanations(client, owner):
    resp = client.post("/api/v1/insights/refresh", headers=owner["headers"])
    assert resp.status_code == 200
    for insight in resp.json():
        assert insight["explanation"], f"insight {insight['id']} lacks explanation"
        assert insight["severity"] in ("info", "warning", "critical")


def test_insight_dismissal(client, owner):
    insights = client.post("/api/v1/insights/refresh", headers=owner["headers"]).json()
    if not insights:
        return  # nothing to dismiss in this dataset
    dismissed = client.post(
        f"/api/v1/insights/{insights[0]['id']}/dismiss", headers=owner["headers"]
    )
    assert dismissed.status_code == 200
    assert dismissed.json()["status"] == "dismissed"
    active_ids = {i["id"] for i in client.get("/api/v1/insights", headers=owner["headers"]).json()}
    assert insights[0]["id"] not in active_ids


def test_global_search(client, owner):
    resp = client.get("/api/v1/search", params={"q": "acme"}, headers=owner["headers"])
    assert resp.status_code == 200
    types = {r["entity_type"] for r in resp.json()}
    assert "client" in types


def test_audit_requires_admin(client, viewer, owner):
    assert client.get("/api/v1/audit", headers=viewer["headers"]).status_code == 403
    assert client.get("/api/v1/audit", headers=owner["headers"]).status_code == 200


def test_search_isolated_between_tenants(client, other_tenant):
    resp = client.get("/api/v1/search", params={"q": "acme"}, headers=other_tenant["headers"])
    assert resp.status_code == 200
    assert resp.json() == []
