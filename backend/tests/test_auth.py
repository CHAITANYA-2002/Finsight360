"""Authentication, RBAC, and tenant-boundary behavior."""


def test_me_returns_profile(client, owner):
    resp = client.get("/api/v1/auth/me", headers=owner["headers"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == "owner@finsightdemo.in"
    assert body["role"] == "owner"


def test_wrong_password_rejected(client, owner):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@finsightdemo.in", "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_duplicate_registration_rejected(client, owner):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@finsightdemo.in",
            "password": "whatever-123",
            "full_name": "Dup",
            "workspace_name": "Dup Co",
        },
    )
    assert resp.status_code == 409


def test_unauthenticated_request_rejected(client):
    assert client.get("/api/v1/dashboard").status_code == 401


def test_refresh_token_cannot_be_used_as_access(client, owner):
    bad = {"Authorization": f"Bearer {owner['tokens']['refresh_token']}"}
    assert client.get("/api/v1/auth/me", headers=bad).status_code == 401


def test_refresh_flow_issues_new_pair(client, owner):
    resp = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": owner["tokens"]["refresh_token"]}
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_viewer_cannot_mutate(client, viewer):
    resp = client.put(
        "/api/v1/budgets",
        json={"category": "food_dining", "monthly_limit": "5000"},
        headers=viewer["headers"],
    )
    assert resp.status_code == 403


def test_viewer_cannot_invite_users(client, viewer):
    resp = client.post(
        "/api/v1/auth/users",
        json={"email": "x@yz.in", "password": "password1", "full_name": "X", "role": "member"},
        headers=viewer["headers"],
    )
    assert resp.status_code == 403


def test_viewer_can_read(client, viewer):
    assert client.get("/api/v1/dashboard", headers=viewer["headers"]).status_code == 200
